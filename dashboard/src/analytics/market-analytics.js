import {
  normalize,
  displayConsultancyName,
  shortConsultancyName,
  namesMatch,
  isNameInList,
  medianOf
} from './formatters.js';
import { monthsBetween, yearsSpanning, periodLabel } from './periods.js';

const MS_PER_DAY = 86_400_000;

function parseIsoDay(isoDate) {
  if (!isoDate || typeof isoDate !== 'string') return null;
  const parsed = Date.parse(`${isoDate.slice(0, 10)}T00:00:00Z`);
  return Number.isNaN(parsed) ? null : parsed;
}

function daysBetween(startIso, endIso) {
  const start = parseIsoDay(startIso);
  const end = parseIsoDay(endIso);
  if (start === null || end === null) return null;
  return Math.max(0, Math.round((end - start) / MS_PER_DAY));
}

function summarizeBucketList(values, ranges) {
  const total = Math.max(1, values.length);
  return ranges.map(({ label, test }) => {
    const count = values.filter(test).length;
    return { label, count, share: (count / total) * 100 };
  });
}

export function computeTimingAnalysis(casosList) {
  const windows = [];
  const byActor = new Map();

  for (const caso of casosList || []) {
    const autuacao = caso.data_autuacao;
    const partiesLabel = (caso.requerentes || []).slice(0, 2).join(' / ') || caso.processo;
    for (const entity of caso.entidades || []) {
      const entryDays = daysBetween(autuacao, entity.data_primeiro_registro);
      const permanenceDays = daysBetween(entity.data_primeiro_registro, entity.data_ultimo_registro);
      if (entryDays === null || permanenceDays === null) continue;

      const consultancy = displayConsultancyName(entity.ator);
      windows.push({
        processo: caso.processo,
        consultancy,
        entryDays,
        permanenceDays,
        startDay: entryDays,
        endDay: entryDays + permanenceDays,
        label: `${partiesLabel.slice(0, 26)} (${shortConsultancyName(consultancy)})`
      });

      const key = normalize(consultancy);
      if (!byActor.has(key)) byActor.set(key, { entries: [], perms: [] });
      byActor.get(key).entries.push(entryDays);
      byActor.get(key).perms.push(permanenceDays);
    }
  }

  const allEntries = windows.map(w => w.entryDays);
  const allPerms = windows.map(w => w.permanenceDays);
  const longTrackingCount = allPerms.filter(d => d > 30).length;

  const entryBuckets = summarizeBucketList(allEntries, [
    { label: '0–30 dias (Preventivo)', test: d => d <= 30 },
    { label: '31–120 dias (Instrução)', test: d => d >= 31 && d <= 120 },
    { label: '121–240 dias (Exigência)', test: d => d >= 121 && d <= 240 },
    { label: '> 240 dias (Tribunal)', test: d => d > 240 }
  ]);

  const permanenceBuckets = summarizeBucketList(allPerms, [
    { label: '0 dias (Ato pontual)', test: d => d === 0 },
    { label: '1–30 dias (Curto prazo)', test: d => d >= 1 && d <= 30 },
    { label: '31–120 dias (Médio prazo)', test: d => d >= 31 && d <= 120 },
    { label: '> 120 dias (Acompanhamento)', test: d => d > 120 }
  ]);

  const ganttCases = [...windows]
    .filter(w => w.permanenceDays > 0 && w.endDay <= 700)
    .sort((a, b) => b.permanenceDays - a.permanenceDays)
    .slice(0, 8);

  return {
    windows,
    totalPairs: windows.length,
    entryMedian: Math.round(medianOf(allEntries)),
    permanenceMedian: Math.round(medianOf(allPerms)),
    longTrackingCount,
    longTrackingShare: windows.length ? (longTrackingCount / windows.length) * 100 : 0,
    entryBuckets,
    permanenceBuckets,
    ganttCases,
    byActor
  };
}

export function summarizeConsultancies(bundle, timing) {
  const annual = bundle?.atuacao_filtros?.todos__todos?.anual || {};
  let totalWithOpinion = 0;
  const caseCounts = new Map();

  for (const yearBlock of Object.values(annual)) {
    totalWithOpinion += yearBlock.n_processos || 0;
    for (const actorRow of yearBlock.atores || []) {
      const display = displayConsultancyName(actorRow.ator);
      const key = normalize(display);
      const prev = caseCounts.get(key) || { name: display, cases: 0 };
      prev.cases += actorRow.n || 0;
      caseCounts.set(key, prev);
    }
  }

  const docsMap = new Map();
  const meetingsMap = new Map();
  for (const row of Object.values(bundle?.indicadores_atuacao_consultoria || {})) {
    const key = normalize(row.consultoria);
    if (row.tipo === 'Documento') docsMap.set(key, (docsMap.get(key) || 0) + (row.valor || 0));
    if (row.tipo === 'Reunião') meetingsMap.set(key, (meetingsMap.get(key) || 0) + (row.valor || 0));
  }

  for (const doc of bundle?.reunioes?.documentos || []) {
    for (const c of doc.consultorias || []) {
      const key = normalize(c);
      if (!meetingsMap.has(key)) meetingsMap.set(key, 0);
    }
  }

  const rows = [...caseCounts.entries()]
    .map(([key, item]) => {
      const actorTiming = timing?.byActor?.get(key);
      return {
        name: item.name,
        cases: item.cases,
        share: totalWithOpinion ? Number(((item.cases / totalWithOpinion) * 100).toFixed(1)) : 0,
        docs: docsMap.get(key) || item.cases,
        meetings: meetingsMap.get(key) || 0,
        entryMed: actorTiming ? Math.round(medianOf(actorTiming.entries)) : 0,
        durMed: actorTiming ? Math.round(medianOf(actorTiming.perms)) : 0
      };
    })
    .sort((a, b) => b.cases - a.cases || a.name.localeCompare(b.name, 'pt-BR'));

  return { totalWithOpinion, rows };
}

export function computeHighlightSummary(casosList, highlightedNames, totalWithOpinion) {
  const target = highlightedNames.length ? highlightedNames : ['LCA'];
  const distinctCases = new Set();
  let rawOccurrences = 0;

  for (const caso of casosList || []) {
    const opinionActors = (caso.entidades || []).filter(e => e.regra !== 'P.presenca_reuniao').map(e => e.ator);
    let matchedInCase = 0;
    for (const actorName of target) {
      if (opinionActors.some(actor => namesMatch(actor, actorName))) matchedInCase += 1;
    }
    if (matchedInCase > 0) {
      distinctCases.add(caso.processo);
      rawOccurrences += matchedInCase;
    }
  }

  const cases = distinctCases.size;
  const overlap = Math.max(0, rawOccurrences - cases);
  const share = totalWithOpinion ? ((cases / totalWithOpinion) * 100).toFixed(1) : '0.0';

  return { cases, selectedCases: cases, share, overlap };
}

export function buildMonthlySeries(mesesSection, casosList, highlightedNames) {
  const totalByMonth = new Map(
    Object.values(mesesSection || {})
      .filter(row => row?.mes)
      .map(row => [row.mes, row.total || 0])
  );
  const knownMonths = [...totalByMonth.keys()].sort();

  const target = highlightedNames.length ? highlightedNames : ['LCA'];
  const highlightByMonth = new Map();
  for (const caso of casosList || []) {
    const month = String(caso.data_autuacao || '').slice(0, 7);
    if (!month) continue;
    if ((caso.atores || []).some(actor => isNameInList(actor, target))) {
      highlightByMonth.set(month, (highlightByMonth.get(month) || 0) + 1);
    }
  }

  const labels = monthsBetween(knownMonths[0], knownMonths[knownMonths.length - 1]);
  const totals = labels.map(month => totalByMonth.get(month) || 0);
  const highlight = labels.map(m => highlightByMonth.get(m) || 0);
  const mean = totals.length ? Number((totals.reduce((s, v) => s + v, 0) / totals.length).toFixed(1)) : 0;
  const median = Number(medianOf(totals).toFixed(1));
  let peakMonth = '';
  let peakValue = 0;
  for (let i = 0; i < totals.length; i += 1) {
    if (totals[i] > peakValue) {
      peakValue = totals[i];
      peakMonth = labels[i];
    }
  }

  return { labels, totals, highlight, mean, median, peakMonth, peakValue, period: periodLabel(labels) };
}

// The year still being extracted is marked with an asterisk: its count is not final.
export function buildAnnualFlowSeries(universoSection, atuacaoAnnual, highlightedNames, extractionDate) {
  const target = highlightedNames.length ? highlightedNames : ['LCA'];
  const years = yearsSpanning(Object.keys(universoSection || {}));
  const extractionYear = String(extractionDate || '').slice(0, 4);
  const sumario = [];
  const ordinario = [];
  const iapa = [];
  const share = [];

  for (const year of years) {
    const u = universoSection[year] || {};
    sumario.push(u.ac_sumario || 0);
    ordinario.push(u.ac_ordinario || 0);
    iapa.push((u.ia || 0) + (u.pa || 0));

    const act = atuacaoAnnual?.[year];
    if (!act || !act.n_processos) {
      share.push(0);
    } else {
      const matched = (act.atores || [])
        .filter(a => isNameInList(a.ator, target))
        .reduce((acc, a) => acc + (a.n || 0), 0);
      share.push(Number(Math.min(100, (matched / act.n_processos) * 100).toFixed(1)));
    }
  }

  return {
    years: years.map(year => (year === extractionYear ? `${year}*` : year)),
    sumario,
    ordinario,
    iapa,
    share
  };
}

// Situation as the consolidation proves it: closed (final judgment or archiving proven), in progress, or without proof.
export function buildCompositionByStage(situacaoClasseSection) {
  const keys = [
    { key: 'ia', label: 'IA' },
    { key: 'pa', label: 'PA' },
    { key: 'ac_ordinario', label: 'AC Ordinário' },
    { key: 'ac_sumario', label: 'AC Sumário' }
  ];
  return keys.map(({ key, label }) => {
    const totals = { label, encerrado: 0, tramitacao: 0, semProva: 0 };
    for (const yearBlock of Object.values(situacaoClasseSection || {})) {
      const entry = yearBlock?.[key];
      if (!entry) continue;
      totals.encerrado += entry.encerrado || 0;
      totals.tramitacao += entry.em_tramitacao || 0;
      totals.semProva += entry.sem_prova || 0;
    }
    return totals;
  });
}

export function buildShareEvolution(atuacaoAnnual, topConsultancies, highlightedNames) {
  const years = Object.keys(atuacaoAnnual || {}).sort();
  const selectedNames = [];
  for (const name of [...highlightedNames, ...topConsultancies.slice(0, 5).map(c => c.name)]) {
    if (!isNameInList(name, selectedNames)) selectedNames.push(displayConsultancyName(name));
    if (selectedNames.length >= 6) break;
  }

  const series = selectedNames.map(name => ({
    name,
    data: years.map(year => {
      const block = atuacaoAnnual[year];
      if (!block || !block.n_processos) return 0;
      const actor = (block.atores || []).find(a => namesMatch(a.ator, name));
      return actor ? Number(((actor.n / block.n_processos) * 100).toFixed(1)) : 0;
    })
  }));

  return { years, series };
}
