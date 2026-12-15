import test from 'node:test';
import assert from 'node:assert/strict';
import { filterProcesses, aggregateMarket, universeSeries, partnershipRows, durationSummary } from '../src/analytics/report-summaries.js';

const filters = { period: 'todos', caseClass: 'todos', rite: 'todos' };
test('filters combine period, class and rite without mutating the source', () => {
  const rows = [{ ano: 2026, classe: 'AC', rito: 'ordinario' }, { ano: 2025, classe: 'ac', rito: 'sumario' }, { ano: 2026, classe: 'pa', rito: '' }];
  assert.deepEqual(filterProcesses(rows, { period: '2026', caseClass: 'ac', rite: 'ordinario' }), [rows[0]]);
  assert.equal(rows.length, 3);
});
test('market recomputes participation from counts and preserves shared authorship', () => {
  const periods = { 2025: { n_processos: 2, atores: [{ ator: 'LCA', n: 2 }, { ator: 'Outra', n: 1 }] }, 2026: { n_processos: 1, atores: [{ ator: 'Outra', n: 1 }] } };
  const result = aggregateMarket(periods, 'todos');
  assert.equal(result.total, 3);
  assert.equal(result.rows[0].share, 2 / 3);
  assert.equal(result.rows.reduce((sum, row) => sum + row.n, 0), 4);
  assert.equal(aggregateMarket(periods, '2024').total, 0);
});
test('universe series respects class and rite without counting metadata as processes', () => {
  const result = universeSeries({ 2026: { total: 20, ac_sumario: 10, ac_ordinario: 5, pa: 3, ia: 2, complexos: 4 } }, { ...filters, caseClass: 'ac', rite: 'ordinario' });
  assert.equal(result[0].total, 5);
});
test('partnership mode distinguishes same-side evidence from co-occurrence', () => {
  const matrix = { atores: ['LCA'], linhas: [{ escritorio: 'Banca', celulas: [5], mesmo_lado: [2] }] };
  assert.equal(partnershipRows(matrix, 'LCA', 'mesmo_lado')[0].n, 2);
  assert.equal(partnershipRows(matrix, 'LCA', 'celulas')[0].n, 5);
  assert.deepEqual(partnershipRows(matrix, 'Ausente', 'mesmo_lado'), []);
});
test('duration uses only dated decisions and keeps missing durations out of the mean', () => {
  const rows = [{ data_decisao: '2026-01-10', duracao_dias: 10 }, { data_decisao: '', duracao_dias: 1000 }, { data_decisao: '2026-02-10', duracao_dias: 20 }, { data_decisao: '2026-02-10', duracao_dias: '' }];
  assert.deepEqual(durationSummary(rows), { total: 4, decided: 2, median: 15, mean: 15 });
});
