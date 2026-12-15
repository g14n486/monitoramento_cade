import { normalize, displayConsultancyName, namesMatch, isNameInList } from './formatters.js';
import { yearsSpanning } from './periods.js';

export function buildPartnershipMatrix(matrixData, firmsData, mode, highlightedNames) {
  const rawActors = (matrixData?.atores || []).map(displayConsultancyName);
  const baseCols = rawActors.slice(0, 8);
  let displayCols = baseCols;
  if (highlightedNames.length === 1) {
    const selected = displayConsultancyName(highlightedNames[0]);
    displayCols = [selected, ...baseCols.filter(c => !namesMatch(c, selected))].slice(0, 8);
  }

  const firmLookup = new Map();
  for (const row of firmsData?.linhas || []) {
    firmLookup.set(normalize(row.escritorio), row);
  }

  let totalTogether = 0;
  let totalSameSide = 0;
  const actorIndexByNorm = new Map(rawActors.map((a, idx) => [normalize(a), idx]));

  const allRows = (matrixData?.linhas || []).map(row => {
    const firmInfo = firmLookup.get(normalize(row.escritorio));
    const portfolio = firmInfo?.processos || 0;
    const withEcon = firmInfo?.com_parecer || 0;
    const propensity = Number(((firmInfo?.taxa_parecer || 0) * 100).toFixed(1));

    const sourceVector = mode === 'same_side' ? (row.mesmo_lado || []) : (row.celulas || []);
    totalTogether += (row.celulas || []).reduce((s, v) => s + v, 0);
    totalSameSide += (row.mesmo_lado || []).reduce((s, v) => s + v, 0);

    const values = {};
    for (const col of rawActors) {
      const idx = actorIndexByNorm.get(normalize(col));
      values[col] = idx !== undefined ? (sourceVector[idx] || 0) : 0;
    }

    const activeTargets = highlightedNames.length ? highlightedNames : ['LCA'];
    const highlightTogether = activeTargets.reduce((sum, name) => {
      const idx = actorIndexByNorm.get(normalize(name));
      return sum + (idx !== undefined ? (row.celulas?.[idx] || 0) : 0);
    }, 0);
    const highlightCases = Math.min(withEcon, highlightTogether);

    return {
      firm: row.escritorio,
      portfolio,
      withEcon,
      propensity,
      highlightCases,
      highlightShare: withEcon ? (highlightCases / withEcon) * 100 : 0,
      gap: Math.max(0, withEcon - highlightCases),
      values
    };
  }).sort((a, b) => b.portfolio - a.portfolio || b.withEcon - a.withEcon);

  const sameSidePct = totalTogether ? ((totalSameSide / totalTogether) * 100).toFixed(1) : '0.0';
  const maxPortfolio = Math.max(1, ...allRows.map(r => r.portfolio));
  const maxGap = Math.max(1, ...allRows.map(r => r.gap));
  const maxCell = Math.max(
    1,
    ...allRows.flatMap(r => displayCols.map(c => r.values[c] || 0))
  );

  return {
    allActors: rawActors,
    displayCols,
    allRows,
    topRows: allRows.slice(0, 15),
    sameSidePct,
    maxPortfolio,
    maxGap,
    maxCell
  };
}

export function buildFirmEvolution(escritoriosSerie) {
  const source = escritoriosSerie?.todos;
  if (!source) return { years: [], series: [] };
  const years = yearsSpanning(Object.keys(source.bases || {}));
  const series = Object.entries(source.series || {})
    .map(([name, yearly]) => ({
      name,
      total: years.reduce((sum, y) => sum + (yearly[y]?.n || 0), 0),
      data: years.map(y => yearly[y]?.n || 0)
    }))
    .sort((a, b) => b.total - a.total)
    .slice(0, 5);
  return { years, series };
}

export function buildCnaeOverview(cnaeSection, cnaeSerieSection, casosList, highlightedNames) {
  const totals = new Map();
  for (const [label, block] of Object.entries(cnaeSection || {})) {
    if (!label.endsWith('_todos')) continue;
    for (const row of block.linhas || []) {
      totals.set(row.setor, (totals.get(row.setor) || 0) + (row.n || 0));
    }
  }

  const target = highlightedNames.length ? highlightedNames : ['LCA'];
  const highlightBySector = new Map();
  for (const caso of casosList || []) {
    if (!(caso.atores || []).some(a => isNameInList(a, target))) continue;
    for (const sec of new Set(caso.cnaes || [])) {
      highlightBySector.set(sec, (highlightBySector.get(sec) || 0) + 1);
    }
  }

  const serieSource = cnaeSerieSection?.todos || {};
  const trendYears = yearsSpanning(Object.keys(serieSource.bases || {}));

  return [...totals.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, 7)
    .map(([name, total]) => {
      const secSeries = serieSource.series?.[name] || {};
      const trend = trendYears.map(year => Math.round((serieSource.bases?.[year] || 0) * (secSeries[year] || 0)));
      return {
        name,
        total,
        highlightCount: highlightBySector.get(name) || 0,
        trend,
        trendYears
      };
    });
}

export function buildNaturezaSeries(naturezaSection) {
  const years = Object.keys(naturezaSection || {}).sort();
  const buckets = [
    { name: 'Aquisição de controle', match: k => k.includes('controle') && !k.includes('consolid') },
    { name: 'Aquisição de participação', match: k => k.includes('participa') },
    { name: 'Aquisição de ativos / JV', match: k => k.includes('ativo') || k.includes('joint') },
    { name: 'Contrato Associativo / Outros', match: () => true }
  ];

  const categories = buckets.map(b => ({ name: b.name, data: [] }));
  for (const year of years) {
    const dist = naturezaSection[year] || {};
    const sums = [0, 0, 0, 0];
    for (const [label, share] of Object.entries(dist)) {
      const lower = label.toLowerCase();
      const idx = buckets.findIndex(b => b.match(lower));
      sums[idx >= 0 ? idx : 3] += Number(share || 0) * 100;
    }
    const total = sums.reduce((a, b) => a + b, 0) || 100;
    sums.forEach((v, idx) => {
      categories[idx].data.push(Number(((v / total) * 100).toFixed(1)));
    });
  }

  return { years, categories };
}

export function buildRequerentesMatrix(matrizReqEsc, topRequerentes, casosList, highlightedNames) {
  const target = highlightedNames.length ? highlightedNames : ['LCA'];
  const highlightRequerentes = new Set();
  for (const caso of casosList || []) {
    if ((caso.atores || []).some(a => isNameInList(a, target))) {
      for (const req of caso.requerentes || []) highlightRequerentes.add(normalize(req));
    }
  }

  const reqStats = new Map();
  for (const yearRows of Object.values(topRequerentes || {})) {
    for (const row of yearRows || []) {
      const name = row.requerente;
      if (!name || normalize(name) === 'outros') continue;
      const prev = reqStats.get(name) || { name, total: 0, sumario: 0, ordinario: 0, firms: {} };
      prev.total += row.n || 0;
      prev.sumario += row.sumarios || 0;
      prev.ordinario += row.ordinarios || 0;
      reqStats.set(name, prev);
    }
  }

  const firmTotals = new Map();
  for (const yearBlock of Object.values(matrizReqEsc || {})) {
    const cols = yearBlock?.colunas || [];
    for (const row of yearBlock?.linhas || []) {
      const name = row.requerente;
      if (!name || normalize(name) === 'outros') continue;
      if (!reqStats.has(name)) {
        reqStats.set(name, { name, total: row.n_acs || 0, sumario: row.n_acs || 0, ordinario: 0, firms: {} });
      }
      const entry = reqStats.get(name);
      (row.celulas || []).forEach((val, idx) => {
        if (!val || !cols[idx]) return;
        const firm = cols[idx];
        entry.firms[firm] = (entry.firms[firm] || 0) + val;
        firmTotals.set(firm, (firmTotals.get(firm) || 0) + val);
      });
    }
  }

  const topFirms = [...firmTotals.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, 7)
    .map(([firm]) => firm);

  const rows = [...reqStats.values()]
    .map(item => ({ ...item, hasHighlight: highlightRequerentes.has(normalize(item.name)) }))
    .sort((a, b) => b.total - a.total);

  return { topFirms, rows };
}
