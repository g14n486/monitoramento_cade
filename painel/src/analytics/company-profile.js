import { normalize } from './formatters.js';
import { mapCaseRecordToRow } from './case-archive-filters.js';
import { classifyPartyMatch } from './case-timeline.js';

function sortCountEntries(countsObj) {
  return Object.entries(countsObj)
    .map(([key, count]) => ({ key, count }))
    .sort((a, b) => b.count - a.count);
}

const UNKNOWN_SECTORS = new Set(['', '—', 'Não identificado']);

function caseStage(status) {
  const text = normalize(status);
  if (text.includes('tramit')) return 'active';
  if (text.includes('sem prova')) return 'unproven';
  return 'decided';
}

function plural(count, singular, pluralForm) {
  return `${count} ${count === 1 ? singular : pluralForm}`;
}

// A company profile from the cases the base links to the company. It states only what those records show:
// a sector, rito, role or duration the records do not have stays empty (null), never a stand-in value.
export function buildCompanyProfile(companyName, matchedRecords, {
  deeSet = new Set(),
  meetingProcessNumbers = new Set(),
  isConsultancyInHighlight = () => false
} = {}) {
  if (!companyName || !matchedRecords?.length) return null;

  const matched = matchedRecords.map(rec => {
    const row = mapCaseRecordToRow(rec, deeSet);
    return {
      ...row,
      role: (classifyPartyMatch(companyName, rec) || { role: 'Parte' }).role,
      stage: caseStage(row.status),
      hasMeeting: meetingProcessNumbers.has(row.processo)
    };
  });

  const totalCases = matched.length;
  const activeCount = matched.filter(c => c.stage === 'active').length;
  const decidedCount = matched.filter(c => c.stage === 'decided').length;
  const unprovenCount = matched.filter(c => c.stage === 'unproven').length;
  const complexCount = matched.filter(c => c.complexo).length;
  const deeCount = matched.filter(c => c.dee).length;
  const meetingCount = matched.filter(c => c.hasMeeting).length;
  const withEconCount = matched.filter(c => c.consultoria && c.consultoria !== '-').length;
  const highlightCount = matched.filter(c => isConsultancyInHighlight(c.consultoria)).length;
  const econPct = ((withEconCount / totalCases) * 100).toFixed(1);

  const durations = matched.map(c => Number(c.duracaoDias) || 0).filter(d => d > 0);
  const avgDuration = durations.length
    ? Math.round(durations.reduce((sum, d) => sum + d, 0) / durations.length)
    : null;

  const ritoCounts = {};
  const sectorCounts = {};
  const roleCounts = {};
  const firmSet = new Set();
  const consSet = new Set();

  for (const item of matched) {
    ritoCounts[item.tipo] = (ritoCounts[item.tipo] || 0) + 1;
    if (!UNKNOWN_SECTORS.has(item.setor)) sectorCounts[item.setor] = (sectorCounts[item.setor] || 0) + 1;
    roleCounts[item.role] = (roleCounts[item.role] || 0) + 1;
    for (const firm of item.escritoriosList || []) firmSet.add(firm);
    for (const cons of item.consultoriasList || []) consSet.add(cons);
  }

  const sortedRitos = sortCountEntries(ritoCounts);
  const sortedRoles = sortCountEntries(roleCounts);

  const topRito = sortedRitos[0].key;
  const ritoSummary = sortedRitos.map(r => `${r.key}: ${r.count}`).join(' · ');
  const primarySector = sortCountEntries(sectorCounts)[0]?.key || null;
  const dominantRole = `${sortedRoles[0].key} (${sortedRoles[0].count})`;

  const sectorClause = primarySector ? `, sobretudo em ${primarySector}` : '';
  const overviewText = `${companyName} aparece em ${plural(totalCases, 'processo', 'processos')} da base do CADE${sectorClause}.`;

  const durationClause = avgDuration === null ? '' : ` Duração média de ${avgDuration} dias.`;
  const highlights = [
    activeCount > 0
      ? {
          level: 'high',
          badge: 'Exposição Ativa',
          title: `${plural(activeCount, 'processo em tramitação', 'processos em tramitação')} no CADE`,
          desc: `${plural(meetingCount, 'processo com reunião registrada', 'processos com reunião registrada')}.`
        }
      : {
          level: 'info',
          badge: 'Acervo Histórico',
          title: `${plural(decidedCount, 'processo encerrado', 'processos encerrados')}`
            + (unprovenCount ? ` · ${plural(unprovenCount, 'sem prova de encerramento', 'sem prova de encerramento')}` : ''),
          desc: `Nenhum processo em tramitação comprovada.${durationClause}`
        },
    {
      level: 'medium',
      badge: 'Ritos & Complexidade',
      title: `Concentração em ${topRito} (${ritoSummary})`,
      desc: `${plural(complexCount, 'caso declarado complexo', 'casos declarados complexos')} e ${deeCount} com participação do DEE.`
    },
    {
      level: withEconCount > 0 ? 'positive' : 'info',
      badge: 'Análise Econômica',
      title: `${withEconCount} de ${plural(totalCases, 'caso', 'casos')} com consultoria econômica (${econPct}%)`,
      desc: consSet.size
        ? `Consultorias associadas nos registros: ${Array.from(consSet).join(', ')}.`
        : 'Nenhuma consultoria econômica registrada nesses processos.'
    }
  ];

  return {
    name: companyName,
    slug: normalize(companyName).replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '') || 'empresa',
    totalCases,
    activeCount,
    decidedCount,
    unprovenCount,
    complexCount,
    deeCount,
    meetingCount,
    withEconCount,
    highlightCount,
    econPct,
    avgDuration,
    topRito,
    ritoSummary,
    primarySector,
    dominantRole,
    overviewText,
    firms: Array.from(firmSet),
    consultancies: Array.from(consSet),
    highlights,
    cases: matched
  };
}

export function filterCompanyCases(cases, { statusFilter = 'all', query = '' } = {}) {
  const qNorm = normalize(query.trim());
  return (cases || []).filter(item => {
    const stage = caseStage(item.status);
    if (statusFilter === 'active' && stage !== 'active') return false;
    if (statusFilter === 'decided' && stage !== 'decided') return false;
    if (qNorm) {
      const hay = normalize(`${item.processo} ${item.tipo} ${item.partes} ${item.escritorio} ${item.consultoria}`);
      if (!hay.includes(qNorm)) return false;
    }
    return true;
  });
}
