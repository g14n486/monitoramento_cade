import test from 'node:test';
import assert from 'node:assert/strict';
import { resolveTheme } from '../src/lca-theme.js';
import {
  buildCaseFlowChart,
  buildCaseStagesChart,
  buildMarketShareChart,
  buildConsultancyActivityChart,
  buildEngagementTimelineChart,
  buildFirmPortfolioChart,
  buildSectorActivityChart,
  buildTransactionTypesChart,
  buildReviewDurationChart,
  buildDurationFactorsChart,
  buildSectorDurationChart,
  buildComplexCasesChart,
  buildMonthlyMeetingsChart,
  buildMeetingParticipantsChart
} from '../src/chart-builders.js';

const customTheme = resolveTheme('light', {
  light: { brand: '#B02817', alert: '#BF9000' }
});

test('CaseFlow uses Yahoo Finance dataZoom and applies editable LCA theme brand and alert colors', () => {
  const mensal = buildCaseFlowChart({
    mode: 'mensal',
    monthly: { labels: ['2025-01', '2025-02'], totals: [40, 50], highlight: [4, 6], mean: 45 },
    annual: { years: ['2025'], sumario: [100], ordinario: [20], iapa: [5], share: [35] },
    highlightLabel: 'LCA',
    hasHighlight: true
  }, customTheme);

  assert.equal(mensal.dataZoom.length, 2);
  assert.equal(mensal.series[0].markLine.lineStyle.color, '#BF9000');
  assert.equal(mensal.series[1].itemStyle.color, '#B02817');

  const anual = buildCaseFlowChart({
    mode: 'anual',
    monthly: { labels: [], totals: [], highlight: [], mean: 0 },
    annual: { years: ['2025'], sumario: [100], ordinario: [20], iapa: [5], share: [35] },
    highlightLabel: 'LCA',
    hasHighlight: true
  }, customTheme);
  assert.equal(anual.series.length, 4);
  assert.equal(anual.series[3].lineStyle.color, '#B02817');
});

test('CaseStages, MarketShare, ConsultancyActivity preserve stacked bar, multi-line endLabel, and multi-grid scatter configs', () => {
  const caseStages = buildCaseStagesChart({
    composition: [
      { label: 'IA', encerrado: 10, tramitacao: 2, semProva: 5 },
      { label: 'AC Sumário', encerrado: 100, tramitacao: 10, semProva: 50 }
    ]
  }, customTheme);
  assert.equal(caseStages.series.length, 3);
  assert.deepEqual(caseStages.series.map(s => s.name), ['Encerrado', 'Em tramitação', 'Sem prova de encerramento']);
  assert.equal(caseStages.series[1].itemStyle.color, '#B02817');
  assert.deepEqual(caseStages.series[2].data, [5, 50]);

  const marketShare = buildMarketShareChart({
    years: ['2024', '2025'],
    series: [{ name: 'LCA', data: [35, 36] }, { name: 'Ecoa', data: [5, 6] }],
    isHighlighted: name => name === 'LCA'
  }, customTheme);
  assert.equal(marketShare.series[0].endLabel.color, '#B02817');
  assert.equal(marketShare.series[0].lineStyle.width, 3);
  assert.equal(marketShare.series[1].lineStyle.width, 1.5);

  const consultancyActivity = buildConsultancyActivityChart({
    consultancies: [{ name: 'LCA', share: 35.8, docs: 300, meetings: 200 }],
    isHighlighted: name => name === 'LCA'
  }, customTheme);
  assert.equal(consultancyActivity.grid.length, 2);
  assert.equal(consultancyActivity.series[0].type, 'bar');
  assert.equal(consultancyActivity.series[1].type, 'scatter');
  assert.equal(consultancyActivity.series[0].data[0].itemStyle.color, '#B02817');
});

test('EngagementTimeline through MeetingParticipants build valid themed ECharts options without hardcoded legacy blue', () => {
  const options = [
    buildEngagementTimelineChart({ mode: 'range', consultancies: [{ name: 'LCA', entryMed: 110, durMed: 35 }], ganttCases: [], overallEntryMedian: 158, isHighlighted: () => true }, customTheme),
    buildEngagementTimelineChart({ mode: 'gantt', consultancies: [], ganttCases: [{ label: 'Caso A', start: 10, end: 80, consultancy: 'LCA' }], overallEntryMedian: 158, isHighlighted: () => true }, customTheme),
    buildFirmPortfolioChart({ mode: 'quadrant', firms: [{ firm: 'BMA', portfolio: 500, propensity: 6, withEcon: 30, highlightCases: 10 }], firmEvolution: { years: [], series: [] }, hasHighlight: true }, customTheme),
    buildFirmPortfolioChart({ mode: 'evolution', firms: [], firmEvolution: { years: ['2024', '2025'], series: [{ name: 'BMA', data: [10, 12] }] }, hasHighlight: true }, customTheme),
    buildSectorActivityChart({ sectors: [{ name: 'Saúde', total: 400, highlightCount: 10 }], highlightLabel: 'LCA', hasHighlight: true }, customTheme),
    buildTransactionTypesChart({ years: ['2024', '2025'], categories: [{ name: 'Controle', data: [60, 58] }, { name: 'Outros', data: [40, 42] }] }, customTheme),
    buildReviewDurationChart({ boxplotRows: [{ label: 'AC Sumário', stats: [0, 1, 4, 14, 30], legal: 30, highlightMedian: 8 }], highlightLabel: 'LCA', hasHighlight: true }, customTheme),
    buildDurationFactorsChart({ factors: [{ name: 'Complexidade', sem: 109, com: 426, diff: '+316,8d' }] }, customTheme),
    buildSectorDurationChart({ sectors: [{ name: 'Saúde', dias: 248, vol: 42, hasHighlight: true }], hasHighlight: true }, customTheme),
    buildComplexCasesChart({ years: ['2024', '2025'], complexSeries: [10, 12], deeSeries: [6, 4] }, customTheme),
    buildMonthlyMeetingsChart({ months: ['2025-01', '2025-02'], highlightCounts: [4, 5], otherCounts: [10, 8], highlightLabel: 'LCA' }, customTheme),
    buildMeetingParticipantsChart({ items: [{ name: 'LCA', value: 248 }], isHighlighted: () => true }, customTheme)
  ];

  for (const option of options) {
    const serialized = JSON.stringify(option);
    assert.ok(!serialized.includes('#1D4ED8'), 'Must not contain hardcoded Tailwind blue #1D4ED8');
    assert.ok(!serialized.includes('#D97706'), 'Must not contain hardcoded Tailwind amber #D97706');
  }
});

test('the portfolio quadrant plots every firm the base has, even small portfolios', () => {
  const firm = { firm: 'Magalhães e Dias Advocacia', portfolio: 1, withEcon: 1, propensity: 100, highlightCases: 0 };
  const options = buildFirmPortfolioChart(
    { mode: 'quadrant', firms: [firm], firmEvolution: { years: [], series: [] }, hasHighlight: true },
    customTheme
  );
  assert.deepEqual(options.series[0].data.map(point => point.name), ['Magalhães e Dias Advocacia']);
});
