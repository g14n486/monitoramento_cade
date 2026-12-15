import test from 'node:test';
import assert from 'node:assert/strict';
import {
  mapCaseRecordToRow,
  filterWindowRows,
  filterMeetingRows
} from '../src/analytics/case-archive-filters.js';

test('maps raw SQLite case record into table row with DEE and duration flags', () => {
  const deeSet = new Set(['08700.000100/2025-10']);
  const row = mapCaseRecordToRow({
    processo: '08700.000100/2025-10',
    classe: 'ac',
    rito: 'ordinario',
    data_autuacao: '2025-03-01',
    partes: ['Empresa A', 'Empresa B'],
    escritorios: ['BMA', 'Mattos Filho'],
    consultorias: ['LCA'],
    setores: ['Saúde'],
    status: 'Em tramitação',
    duracao_dias: 120,
    status_prazo: 'Prazo excedido',
    no_prazo: false,
    declarado_complexo: true,
    tem_terceiro_interessado: true
  }, deeSet);

  assert.equal(row.tipo, 'AC Ordinário');
  assert.equal(row.consultoria, 'LCA');
  assert.equal(row.papel, 'Com terceiro');
  assert.equal(row.tempestividade, 'Acima do prazo');
  assert.equal(row.complexo, true);
  assert.equal(row.dee, true);
});

test('a case without proven closing keeps its duration and complexity unknown instead of zero and false', () => {
  const row = mapCaseRecordToRow({ processo: 'P', classe: 'ac', rito: 'ordinario', duracao_dias: null, declarado_complexo: null }, new Set());
  assert.equal(row.duracaoDias, null);
  assert.equal(row.duracao, '—');
  assert.equal(row.complexo, null);
  assert.equal(row.terceiro, null);
  assert.equal(row.status, 'Sem prova de encerramento');
});

test('filters timing window rows by search query and highlight mode', () => {
  const windows = [
    { processo: 'P1', consultancy: 'LCA', label: 'Alpha (LCA)', entryDays: 10, permanenceDays: 45, endDay: 55 },
    { processo: 'P2', consultancy: 'Ecoa', label: 'Beta (Ecoa)', entryDays: 30, permanenceDays: 10, endDay: 40 }
  ];
  const isHighlighted = name => name === 'LCA';
  const deeSet = new Set(['P1']);

  const onlyHl = filterWindowRows(windows, { query: '', highlightFilter: 'only', isHighlighted, deeSet });
  assert.equal(onlyHl.length, 1);
  assert.equal(onlyHl[0].processo, 'P1');
  assert.equal(onlyHl[0].dee, true);
  assert.equal(onlyHl[0].status, 'Acompanhamento');

  const withoutHl = filterWindowRows(windows, { query: 'beta', highlightFilter: 'without', isHighlighted, deeSet });
  assert.equal(withoutHl.length, 1);
  assert.equal(withoutHl[0].processo, 'P2');
  assert.equal(withoutHl[0].status, 'Ato pontual');
});

test('filters meeting documents by highlight, firm tag, and search query', () => {
  const docs = [
    { processo: 'M1', data: '2025-04-10', titulo: 'Ata', participantes: ['João'], escritorios: ['BMA'], consultorias: ['LCA'], status_leitura: 'legivel', sei: '123' },
    { processo: 'M2', data: '2025-05-12', titulo: 'Lista', participantes: ['Maria'], escritorios: ['Pinheiro Neto'], consultorias: ['Ecoa'], status_leitura: 'parcial', sei: '456' }
  ];
  const isConsultancyInHighlight = text => text.includes('LCA');
  const deeSet = new Set();

  const bmaOnly = filterMeetingRows(docs, {
    query: '',
    highlightFilter: 'all',
    firms: ['BMA'],
    isConsultancyInHighlight,
    deeSet
  });
  assert.equal(bmaOnly.length, 1);
  assert.equal(bmaOnly[0].processo, 'M1');
  assert.equal(bmaOnly[0].status, 'Legível');

  const competitors = filterMeetingRows(docs, {
    query: '456',
    highlightFilter: 'without',
    firms: [],
    isConsultancyInHighlight,
    deeSet
  });
  assert.equal(competitors.length, 1);
  assert.equal(competitors[0].processo, 'M2');
  assert.equal(competitors[0].status, 'Revisão');
});

test('newly collected cases keep unknown procedure and deadline fields visible', () => {
  const row = mapCaseRecordToRow({ processo: 'P', classe: 'ac', indexed_documents: 3 }, new Set());
  assert.equal(row.tipo, 'AC');
  assert.equal(row.tempestividade, '—');
  assert.equal(row.papel, '—');
  assert.equal(row.n_documentos, 3);
});
