// Runs every route the dashboard uses against the real consolidated base, as `case-consolidation build` writes it:
//   CONSOLIDADO=../data/consolidado.sqlite3 npm test
// Without CONSOLIDADO (or without the file) the test is skipped. It prints the time of each route.
import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync } from 'node:fs';
import { DatabaseSync } from 'node:sqlite';
import { SCREEN_CONTRACT, openConsolidatedBase } from '../server/consolidated-base.js';
import { queryBase } from '../server/queries.js';
import { isNameInList } from '../src/analytics/formatters.js';
import * as market from '../src/analytics/market-analytics.js';
import * as network from '../src/analytics/network-analytics.js';
import * as processAnalytics from '../src/analytics/process-analytics.js';
import * as charts from '../src/chart-builders.js';
import { resolveTheme } from '../src/lca-theme.js';
import { SCREEN_SCHEMA } from './base-fixture.js';

const basePath = process.env.CONSOLIDADO;
const skip = !basePath || !existsSync(basePath) ? 'CONSOLIDADO não aponta para a base consolidada' : false;

async function timed(label, run) {
  const start = performance.now();
  const result = await run();
  console.log(`  ${label}: ${(performance.now() - start).toFixed(1)} ms`);
  return result;
}

function columnsOf(database) {
  const tables = database.prepare("SELECT name FROM sqlite_master WHERE type = 'table' AND name LIKE 'tela_%' ORDER BY name").all();
  return Object.fromEntries(tables.map(({ name }) => [name, database.prepare(`PRAGMA table_info(${name})`).all().map(column => column.name)]));
}

test('the screen tables of the base are the ones the test fixture copies', { skip }, () => {
  const real = new DatabaseSync(basePath, { readOnly: true });
  const copy = new DatabaseSync(':memory:');
  copy.exec(SCREEN_SCHEMA);
  try {
    assert.deepEqual(columnsOf(real), columnsOf(copy));
    assert.equal(real.prepare("SELECT valor FROM tela_meta WHERE chave = 'contrato'").get().valor, SCREEN_CONTRACT);
  } finally { real.close(); copy.close(); }
});

test('every route answers on the real base and a real dossier opens', { skip }, async () => {
  const base = openConsolidatedBase(basePath);
  const ask = (route, params) => timed(route, () => queryBase(base, route, params));
  try {
    const bundle = await ask('dashboard');
    assert.equal(bundle.casesTotal, bundle.base.processos);
    const page = await ask('cases', { q: '', filters: {} });
    assert.equal(page.total, bundle.casesTotal);
    const first = page.rows[0];
    await ask('cases', { q: 's a', filters: { types: ['AC Ordinário'], risks: ['Atuação do DEE'], sectors: [first.setores[0] || 'x'] } });
    await ask('case-totals', { filters: { types: ['AC Sumário'] }, highlight: ['LCA Consultores'] });
    await ask('related-cases', { number: first.processo, parties: first.partes });
    await ask('company-cases', { company: first.partes[0] || 'x' });
    const opened = await ask('dossier', { number: first.processo });
    assert.equal(opened.case.processo, first.processo);
    assert.ok(Array.isArray(opened.documents) && Array.isArray(opened.case.andamentos) && Array.isArray(opened.case.etapas));
    assert.ok(opened.documents.length <= first.n_documentos);
    assert.ok(opened.case.andamentos.every(movement => !String(movement.descricao).includes('@')), 'no e-mail reaches the screen');
  } finally { base.close(); }
});

function numbersIn(value, path = '$', found = []) {
  if (typeof value === 'number' && !Number.isFinite(value)) found.push(path);
  else if (value && typeof value === 'object') for (const [k, v] of Object.entries(value)) numbersIn(v, `${path}.${k}`, found);
  return found;
}

// The computeds of useDashboard, in the same order, over the bundle the base gives: no throw and no NaN in any chart.
test('every analysis and chart of the dashboard builds from the report of the base', { skip }, async () => {
  const base = openConsolidatedBase(basePath);
  try {
    const bundle = await queryBase(base, 'dashboard');
    const highlighted = ['LCA'];
    const isHighlighted = name => isNameInList(name, highlighted);
    const theme = resolveTheme('light');
    const casos = Object.values(bundle.casos || {});
    const timing = market.computeTimingAnalysis(casos);
    const consultancies = market.summarizeConsultancies(bundle, timing);
    const share = market.buildShareEvolution(bundle.atuacao_filtros?.todos__todos?.anual, consultancies.rows, highlighted);
    const matrix = network.buildPartnershipMatrix(bundle.matriz_bancas_filtros?.todos__todos__todos, bundle.bancas_filtros?.todos__todos__todos, 'same_side', highlighted);
    const cnae = network.buildCnaeOverview(bundle.cnae, bundle.cnae_serie, casos, highlighted);
    const durations = processAnalytics.buildDurationAnalytics(bundle.prazos_analise, bundle.complexos, bundle.dee, casos, highlighted);
    const meetings = processAnalytics.buildMeetingsAnalytics(bundle.reunioes, highlighted);
    const built = {
      highlight: market.computeHighlightSummary(casos, highlighted, consultancies.totalWithOpinion),
      requerentes: network.buildRequerentesMatrix(bundle.matriz_req_esc, bundle.top_requerentes, casos, highlighted),
      caseFlow: charts.buildCaseFlowChart({ mode: 'mensal', monthly: market.buildMonthlySeries(bundle.meses, casos, highlighted),
        annual: market.buildAnnualFlowSeries(bundle.universo, bundle.atuacao_filtros?.todos__todos?.anual, highlighted), highlightLabel: 'LCA', hasHighlight: true }, theme),
      caseStages: charts.buildCaseStagesChart({ composition: market.buildCompositionByStage(bundle.situacao_classe) }, theme),
      marketShare: charts.buildMarketShareChart({ years: share.years, series: share.series, isHighlighted }, theme),
      activity: charts.buildConsultancyActivityChart({ consultancies: consultancies.rows, isHighlighted }, theme),
      engagement: charts.buildEngagementTimelineChart({ mode: 'range', consultancies: consultancies.rows, ganttCases: timing.ganttCases,
        overallEntryMedian: timing.entryMedian, isHighlighted }, theme),
      firms: charts.buildFirmPortfolioChart({ mode: 'quadrant', firms: matrix.allRows, firmEvolution: network.buildFirmEvolution(bundle.escritorios_serie), hasHighlight: true }, theme),
      sectors: charts.buildSectorActivityChart({ sectors: cnae, highlightLabel: 'LCA', hasHighlight: true }, theme),
      natureza: charts.buildTransactionTypesChart(network.buildNaturezaSeries(bundle.natureza), theme),
      review: charts.buildReviewDurationChart({ boxplotRows: durations.boxplotRows, highlightLabel: 'LCA', hasHighlight: true }, theme),
      factors: charts.buildDurationFactorsChart({ factors: durations.factors }, theme),
      slowSectors: charts.buildSectorDurationChart({ sectors: durations.slowSectors, hasHighlight: true }, theme),
      complex: charts.buildComplexCasesChart(durations.yearlyComplexDee, theme),
      monthlyMeetings: charts.buildMonthlyMeetingsChart({ ...meetings.monthly, highlightLabel: 'LCA' }, theme),
      participants: charts.buildMeetingParticipantsChart({ items: meetings.topConsultancies, isHighlighted }, theme)
    };
    const broken = Object.entries(built).flatMap(([name, value]) => numbersIn(value, name));
    assert.deepEqual(broken, []);
    assert.ok(built.highlight.cases >= 1, 'the default highlight (LCA) finds the cases of LCA Consultores');
  } finally { base.close(); }
});
