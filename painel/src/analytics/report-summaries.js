export const CLASS_LABELS = { ac_sumario: 'AC sumário', ac_ordinario: 'AC ordinário', ia: 'Inquérito administrativo', pa: 'Processo administrativo' };

export function filterProcesses(rows, { period, caseClass, rite }) {
  return rows.filter(row => (period === 'todos' || String(row.ano) === period)
    && (caseClass === 'todos' || row.classe?.toLowerCase() === caseClass)
    && (rite === 'todos' || (row.rito || 'sem_rito') === rite));
}

export function universeSeries(periods, filters) {
  const keys = Object.keys(CLASS_LABELS).filter(key => {
    const [caseClass, rite = 'sem_rito'] = key.split('_');
    return (filters.caseClass === 'todos' || caseClass === filters.caseClass)
      && (filters.rite === 'todos' || rite === filters.rite);
  });
  return Object.entries(periods).filter(([period]) => filters.period === 'todos' || period.slice(0, 4) === filters.period)
    .map(([period, counts]) => ({ period, total: keys.reduce((sum, key) => sum + (counts[key] || 0), 0),
      ...Object.fromEntries(keys.map(key => [key, counts[key] || 0])) }));
}

export function aggregateMarket(periods, period) {
  let total = 0;
  const counts = new Map();
  for (const [year, activity] of Object.entries(periods || {})) {
    if (period !== 'todos' && year !== period) continue;
    total += activity.n_processos;
    for (const { ator, n } of activity.atores) counts.set(ator, (counts.get(ator) || 0) + n);
  }
  return { total, rows: [...counts].map(([ator, n]) => ({ ator, n, share: total ? n / total : 0 }))
    .sort((a, b) => b.n - a.n || a.ator.localeCompare(b.ator, 'pt-BR')) };
}

export function partnershipRows(matrix, actor, mode) {
  const index = matrix?.atores.indexOf(actor) ?? -1;
  if (index < 0) return [];
  return matrix.linhas.map(row => ({ escritorio: row.escritorio, n: row[mode]?.[index] || 0 }))
    .filter(row => row.n > 0).sort((a, b) => b.n - a.n);
}

export function durationSummary(rows) {
  const durations = rows.filter(row => row.data_decisao && typeof row.duracao_dias === 'number' && row.duracao_dias >= 0)
    .map(row => row.duracao_dias).sort((a, b) => a - b);
  const middle = Math.floor(durations.length / 2);
  return { total: rows.length, decided: durations.length,
    median: durations.length ? (durations[middle] + durations[Math.floor((durations.length - 1) / 2)]) / 2 : null,
    mean: durations.length ? durations.reduce((sum, days) => sum + days, 0) / durations.length : null };
}
