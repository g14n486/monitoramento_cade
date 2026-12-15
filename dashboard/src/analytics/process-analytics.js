import { displayConsultancyName, shortConsultancyName, isNameInList, medianOf } from './formatters.js';
import { monthsBetween, yearsSpanning } from './periods.js';

const DURATION_SEGMENTS = Object.freeze([
  { key: 'todos_ac_sumario', rito: 'AC Sumário (Geral)', short: 'AC Sumário', legal: '30 d', legalNum: 30, pred: c => c.classe === 'ac' && c.rito === 'sumario' },
  { key: 'todos_ac_ordinario', rito: 'AC Ordinário (Geral)', short: 'AC Ordinário', legal: '240 d', legalNum: 240, pred: c => c.classe === 'ac' && c.rito === 'ordinario' },
  { key: 'todos_ac_complexo', rito: 'AC Ordinário, Complexo', short: 'AC Complexo', legal: '330 d', legalNum: 330, pred: c => c.declarado_complexo },
  { key: 'todos_ac_nao_complexo', rito: 'AC Ordinário, Sem Complex.', short: null, legal: '240 d', legalNum: 240, pred: null },
  { key: 'todos_ac_terceiro', rito: 'AC Ordinário, Com Terceiro', short: null, legal: '240/330 d', legalNum: 240, pred: null },
  { key: 'todos_ac_consultoria', rito: 'AC Ordinário, Com Parecer', short: 'AC c/ Parecer', legal: '240/330 d', legalNum: 330, pred: c => c.classe === 'ac' && c.rito === 'ordinario' },
  { key: 'todos_ia', rito: 'Inquérito Administrativo (IA)', short: 'IA', legal: '180 d', legalNum: 180, pred: c => c.classe === 'ia' },
  { key: 'todos_pa', rito: 'Processo Administrativo (PA)', short: null, legal: '5 anos', legalNum: 1825, pred: null }
]);

const FACTOR_DEFS = Object.freeze([
  { key: 'complexidade', name: 'Complexidade' },
  { key: 'terceiro_interessado', name: 'Terceiro petic.' },
  { key: 'consultoria_economica', name: 'Parecer econ.' }
]);

const formatDays = v => v == null ? '—' : `${Number(v).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} d`;
const formatPct = v => v == null ? '—' : `${(Number(v) * 100).toLocaleString('pt-BR', { maximumFractionDigits: 1 })}%`;

export function buildDurationAnalytics(prazosAnalise, complexosSection, deeSection, casosList, highlightedNames) {
  const ind = prazosAnalise?.indicadores || {};
  const target = highlightedNames.length ? highlightedNames : ['LCA'];
  const highlightCases = (casosList || []).filter(caso => (caso.atores || []).some(a => isNameInList(a, target)));

  const medianForSubset = predicate => {
    const days = highlightCases
      .filter(predicate)
      .map(c => c.duracao_dias)
      .filter(d => typeof d === 'number' && d >= 0);
    return days.length ? Math.round(medianOf(days)) : null;
  };

  const tableRows = DURATION_SEGMENTS.map(seg => {
    const stat = ind[seg.key] || {};
    return {
      rito: seg.rito,
      total: stat.n_total || 0,
      media: formatDays(stat.media_dias),
      mediana: formatDays(stat.mediana_dias),
      iqr: stat.p25_dias != null && stat.p75_dias != null
        ? `${Number(stat.p25_dias).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} – ${Number(stat.p75_dias).toLocaleString('pt-BR', { maximumFractionDigits: 1 })}`
        : '—',
      legal: seg.legal,
      pctPrazo: formatPct(stat.taxa_no_prazo)
    };
  });

  const boxplotRows = DURATION_SEGMENTS
    .filter(seg => seg.short && ind[seg.key])
    .map(seg => {
      const s = ind[seg.key];
      const upperWhisker = Math.min(s.max_dias || s.p75_dias || 0, Math.round((s.p75_dias || 0) * 1.45));
      return {
        label: seg.short,
        stats: [s.min_dias || 0, s.p25_dias || 0, s.mediana_dias || 0, s.p75_dias || 0, upperWhisker],
        legal: seg.legalNum,
        highlightMedian: seg.pred ? medianForSubset(seg.pred) : null
      };
    });

  const rawFactors = prazosAnalise?.fatores_impacto || {};
  const factors = FACTOR_DEFS
    .filter(f => rawFactors[f.key])
    .map(f => {
      const entry = rawFactors[f.key];
      const diff = Number(entry.diff_media_dias || 0);
      return {
        name: f.name,
        sem: Number(entry.sem?.media_dias || 0),
        com: Number(entry.com?.media_dias || 0),
        diff: `+${diff.toLocaleString('pt-BR', { maximumFractionDigits: 1 })}d`
      };
    });

  const highlightSectors = new Set(highlightCases.flatMap(c => c.cnaes || []));
  const slowSectors = (prazosAnalise?.setores_duracao?.ordinario || [])
    .filter(s => (s.n_total || 0) >= 8)
    .sort((a, b) => (b.media_dias || 0) - (a.media_dias || 0))
    .slice(0, 6)
    .map(s => ({
      name: s.setor.length > 26 ? `${s.setor.slice(0, 24)}…` : s.setor,
      fullName: s.setor,
      dias: Math.round(s.media_dias || 0),
      vol: s.n_total || 0,
      hasHighlight: highlightSectors.has(s.setor)
    }));

  const complexByYear = new Map();
  const complexList = Object.values(complexosSection || {});
  const complexNumbers = new Set();
  for (const item of complexList) {
    if (item.ano) complexByYear.set(String(item.ano), (complexByYear.get(String(item.ano)) || 0) + 1);
    if (item.processo) complexNumbers.add(item.processo);
  }

  const deeByYear = deeSection?.por_ano || {};
  const years = yearsSpanning([...complexByYear.keys(), ...Object.keys(deeByYear)]);

  const highlightComplexCount = highlightCases.filter(c => c.declarado_complexo || complexNumbers.has(c.processo)).length;
  const highlightComplexShare = complexList.length
    ? ((highlightComplexCount / complexList.length) * 100).toFixed(1)
    : '0.0';

  const overall = ind.todos_todos || {};

  return {
    overall: {
      mediaDias: Number(overall.media_dias || 0).toLocaleString('pt-BR', { maximumFractionDigits: 1 }),
      medianaDias: Number(overall.mediana_dias || 0).toLocaleString('pt-BR', { maximumFractionDigits: 1 }),
      decididos: overall.n_com_decisao || 0,
      noPrazo: overall.n_no_prazo || 0,
      total: overall.n_total || 0,
      taxaNoPrazo: formatPct(overall.taxa_no_prazo)
    },
    complexTotal: complexList.length,
    complexPct: overall.n_total ? ((complexList.length / overall.n_total) * 100).toFixed(1) : '0.0',
    highlightComplexShare,
    dee: deeSection?.indicadores || { processos: 0, processos_peca_substantiva: 0, documentos: 0 },
    tableRows,
    boxplotRows,
    factors,
    slowSectors,
    yearlyComplexDee: {
      years,
      complexSeries: years.map(y => complexByYear.get(y) || 0),
      deeSeries: years.map(y => deeByYear[y] || 0)
    }
  };
}

export function buildMeetingsAnalytics(reunioesSection, highlightedNames) {
  const docs = reunioesSection?.documentos || [];
  const target = highlightedNames.length ? highlightedNames : ['LCA'];
  const byMonth = new Map();
  const consultancyCounts = new Map();
  const firmCounts = new Map();

  for (const doc of docs) {
    const month = String(doc.data || '').slice(0, 7);
    const consultancies = doc.consultorias || [];
    const firms = doc.escritorios || [];

    if (month) {
      const bucket = byMonth.get(month) || { highlight: 0, other: 0 };
      if (consultancies.some(c => isNameInList(c, target))) bucket.highlight += 1;
      else bucket.other += 1;
      byMonth.set(month, bucket);
    }

    for (const c of new Set(consultancies)) {
      const label = displayConsultancyName(c);
      consultancyCounts.set(label, (consultancyCounts.get(label) || 0) + 1);
    }
    for (const f of new Set(firms)) {
      firmCounts.set(f, (firmCounts.get(f) || 0) + 1);
    }
  }

  const meetingMonths = [...byMonth.keys()].sort();
  const months = monthsBetween(meetingMonths[0], meetingMonths[meetingMonths.length - 1]);
  const noMeetings = { highlight: 0, other: 0 };
  return {
    indicadores: reunioesSection?.indicadores || {
      documentos: docs.length,
      processos: 0,
      participantes_identificados: 0,
      organizacoes_identificadas: 0
    },
    monthly: {
      months,
      highlightCounts: months.map(m => (byMonth.get(m) || noMeetings).highlight),
      otherCounts: months.map(m => (byMonth.get(m) || noMeetings).other)
    },
    topConsultancies: [...consultancyCounts.entries()]
      .sort((a, b) => b[1] - a[1])
      .slice(0, 8)
      .map(([name, value]) => ({ name, shortName: shortConsultancyName(name), value })),
    topFirms: [...firmCounts.entries()]
      .sort((a, b) => b[1] - a[1])
      .slice(0, 8)
      .map(([name, value]) => ({ name, shortName: name, value }))
  };
}
