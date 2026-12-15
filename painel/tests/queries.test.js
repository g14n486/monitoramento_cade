import test from 'node:test';
import assert from 'node:assert/strict';
import { queryBase } from '../server/queries.js';
import { baseWith } from './base-fixture.js';

test('case search normalizes accents and binds user input', async () => {
  const db = baseWith([{ processo: 'a', busca: 'a aquisicao' }]);
  try {
    assert.equal((await queryBase(db, 'cases', { q: 'Aquisição' })).total, 1);
    assert.equal((await queryBase(db, 'cases', { q: "' OR 1=1 --" })).total, 0);
    assert.throws(() => db.rows('DELETE FROM tela_caso'), /readonly|query_only/i);
  } finally { db.close(); }
});

test('a count without rows is answered without reading any record', async () => {
  const db = baseWith([{ processo: 'A' }, { processo: 'B', classe: 'pa' }]);
  try {
    assert.deepEqual(await queryBase(db, 'cases', { limit: 0, filters: { types: ['PA'] } }), { total: 1, rows: [] });
  } finally { db.close(); }
});

test('the dossier is read from the screen tables of the case, in the shape the dossier view reads', async () => {
  const db = baseWith([{ processo: 'P' }, { processo: 'Q' }], [], {
    tela_documento: [{ processo: 'P', sei: '00001', titulo: 'Parecer', categoria: 'Parecer', data: '2026-01-02', url: 'https://sei/1' }],
    tela_andamento: [
      { processo: 'P', ordem: 0, data: '2026-01-02T09:00:00', unidade: 'SG', descricao: 'Processo autuado' },
      { processo: 'P', ordem: 1, data: '2026-01-03T09:00:00', unidade: 'SG', descricao: 'Recebido', sei: '00001' }
    ],
    tela_etapa: [
      { processo: 'P', ordem: 1, titulo: 'Autuação', data: '2026-01-02', situacao: 'alcancada', sei: '00001' },
      { processo: 'P', ordem: 2, titulo: 'Decisão', situacao: 'sem_registro' }
    ],
    tela_evento: [{ processo: 'P', tipo: 'rito_adotado', data: '2026-01-02', valor: 'ordinario', forca: 'direto' }]
  });
  try {
    const found = await queryBase(db, 'dossier', { number: 'P' });
    assert.deepEqual(found.documents.map(d => [d.sei, d.category, d.url]), [['00001', 'Parecer', 'https://sei/1']]);
    assert.deepEqual(found.case.andamentos.map(a => [a.data, a.sei]), [['2026-01-03T09:00:00', '00001'], ['2026-01-02T09:00:00', null]], 'newest first');
    assert.deepEqual(found.case.etapas.map(e => [e.title, e.date, e.status, e.docs]),
      [['Autuação', '2026-01-02', 'alcancada', ['SEI 00001']], ['Decisão', null, 'sem_registro', []]]);
    assert.deepEqual(found.case.eventos.map(e => [e.tipo, e.forca]), [['rito_adotado', 'direto']]);
    const without = await queryBase(db, 'dossier', { number: 'Q' });
    assert.deepEqual([without.documents, without.case.andamentos, without.case.etapas], [[], [], []]);
    await assert.rejects(queryBase(db, 'dossier', { number: 'inexistente' }));
  } finally { db.close(); }
});

test('an unknown route is refused', async () => {
  const db = baseWith();
  try {
    await assert.rejects(queryBase(db, 'overview'), /Consulta desconhecida/);
  } finally { db.close(); }
});

test('case filters combine year, class and rite and keep counts consistent with rows', async () => {
  const db = baseWith([
    { processo: 'A', ano: 2026, classe: 'ac', rito: 'ordinario' },
    { processo: 'B', ano: 2026, classe: 'ac', rito: 'sumario' },
    { processo: 'C', ano: 2025, classe: 'pa', rito: '' }
  ]);
  try {
    const selected = await queryBase(db, 'cases', { filters: { period: '2026', caseClass: 'ac', rite: 'ordinario' } });
    assert.equal(selected.total, 1);
    assert.equal(selected.rows[0].processo, 'A');
    const noRite = await queryBase(db, 'cases', { filters: { rite: 'sem_rito' } });
    assert.equal(noRite.rows[0].processo, 'C');
  } finally { db.close(); }
});

test('dashboard bundle loads analytical sections while skipping heavy process lists', async () => {
  const db = baseWith([{ processo: 'P1' }], [
    ['base', 0, 'processos', 8474],
    ['prazos_analise', 0, 'indicadores', { todos_todos: { media_dias: 134.7 } }],
    ['prazos_analise', 1, 'processos', [{ processo: 'skip-me' }]],
    ['reunioes', 0, 'indicadores', { documentos: 10 }],
    ['reunioes', 1, 'pendencias_leitura', [{ sei: 'skip' }]]
  ]);
  try {
    const bundle = await queryBase(db, 'dashboard');
    assert.equal(bundle.base.processos, 8474);
    assert.equal(bundle.prazos_analise.indicadores.todos_todos.media_dias, 134.7);
    assert.equal('processos' in bundle.prazos_analise, false);
    assert.equal('pendencias_leitura' in bundle.reunioes, false);
    assert.equal(bundle.casesTotal, 1);
  } finally { db.close(); }
});

test('case search filters by type, risk, DEE, highlight mode, sector and firm through columns and tags', async () => {
  const db = baseWith([
    { processo: 'A', classe: 'ac', rito: 'ordinario', declarado_complexo: 1, com_parecer_economico: 1, dee: true, consultorias: ['LCA'], escritorios: ['BMA'], setores: ['Saúde'] },
    { processo: 'B', classe: 'ac', rito: 'sumario', com_parecer_economico: 1, tem_terceiro_interessado: 1, consultorias: ['Ecoa'], escritorios: ['Mattos Filho'], setores: ['Energia'] },
    { processo: 'C', ano: 2025, classe: 'pa', escritorios: ['BMA'], setores: ['Saúde'] }
  ]);
  const only = async filters => (await queryBase(db, 'cases', { filters })).rows.map(r => r.processo);
  try {
    assert.deepEqual(await only({ types: ['AC Ordinário'], highlightConsultancies: ['LCA'], highlightMode: 'only' }), ['A']);
    assert.deepEqual(await only({ highlightConsultancies: ['LCA'], highlightMode: 'without' }), ['B']);
    assert.deepEqual(await only({ risks: ['Declarado Complexo'], firms: ['BMA'], sectors: ['Saúde'] }), ['A']);
    assert.deepEqual(await only({ risks: ['Atuação do DEE'] }), ['A']);
    assert.deepEqual(await only({ onlyDee: true }), ['A']);
    assert.deepEqual(await only({ firms: ['BMA'] }), ['A', 'C']);
    assert.deepEqual(await only({ sectors: ['Bancos'] }), []);
  } finally { db.close(); }
});

test('case search finds a company by its name, accents and punctuation aside', async () => {
  const db = baseWith([
    { processo: 'P1', partes: ['Petróleo Brasileiro S.A.'], busca: 'p1 petroleo brasileiro s a' },
    { processo: 'P2', partes: ['Vale S.A.'], busca: 'p2 vale s a' }
  ]);
  try {
    const res = await queryBase(db, 'cases', { filters: { company: 'Petróleo Brasileiro' } });
    assert.deepEqual(res.rows.map(r => r.processo), ['P1']);
  } finally { db.close(); }
});

test('related-cases returns only cases proven in progress that share a party, the current one aside', async () => {
  const db = baseWith([
    { processo: 'P1', ano: 2024, situacao: 'em_tramitacao', partes: ['Flash', 'Alelo'] },
    { processo: 'P2', ano: 2025, situacao: 'em_tramitacao', partes: ['ABRASEL', 'Alelo'] },
    { processo: 'P3', ano: 2023, situacao: 'encerrado', partes: ['Alelo', 'Outra'] },
    { processo: 'P4', ano: 2023, situacao: '', partes: ['Alelo'] }
  ]);
  try {
    const related = await queryBase(db, 'related-cases', { number: 'P1', parties: ['Flash', 'Alelo'] });
    assert.deepEqual(related.rows.map(r => r.processo), ['P2']);
    assert.deepEqual((await queryBase(db, 'related-cases', { number: 'P1', parties: [] })).rows, []);
  } finally { db.close(); }
});

test('company-cases returns all cases involving a company ordered by year desc', async () => {
  const db = baseWith([
    { processo: 'P1', ano: 2024, partes: ['Alelo'] },
    { processo: 'P2', ano: 2026, partes: ['Alelo'] },
    { processo: 'P3', ano: 2026, partes: ['Outra'] }
  ]);
  try {
    const companyRes = await queryBase(db, 'company-cases', { company: 'Alelo' });
    assert.deepEqual(companyRes.rows.map(r => r.processo), ['P2', 'P1']);
  } finally { db.close(); }
});

test('the totals of a filtered selection are counted, not estimated', async () => {
  const db = baseWith([
    { processo: 'A', classe: 'ac', rito: 'sumario', n_documentos: 10, com_parecer_economico: 1, consultorias: ['LCA'], setores: ['Saúde'] },
    { processo: 'B', classe: 'ac', rito: 'sumario', n_documentos: 4, com_parecer_economico: 1, consultorias: ['Ecoa'], setores: ['Saúde'] },
    { processo: 'C', classe: 'ac', rito: 'sumario', n_documentos: 6, setores: ['Saúde'] },
    { processo: 'D', classe: 'pa', n_documentos: 50, com_parecer_economico: 1, consultorias: ['LCA'], setores: ['Saúde'] }
  ]);
  try {
    const totals = await queryBase(db, 'case-totals', { filters: { types: ['AC Sumário'], sectors: ['Saúde'] }, highlight: ['LCA'] });
    assert.deepEqual(totals, { cases: 3, documents: 20, withOpinion: 2, highlighted: 1 });
    assert.deepEqual(await queryBase(db, 'case-totals', { filters: { types: ['IA'] }, highlight: [] }), { cases: 0, documents: 0, withOpinion: 0, highlighted: 0 });
  } finally { db.close(); }
});

test('a highlight by short name finds the consultancy published by its full name', async () => {
  const db = baseWith([
    { processo: 'A', classe: 'ac', rito: 'sumario', com_parecer_economico: 1, consultorias: ['LCA Consultores'] },
    { processo: 'B', classe: 'ac', rito: 'sumario', com_parecer_economico: 1, consultorias: ['Eduardo Pontual Ribeiro'] },
    { processo: 'C', classe: 'ac', rito: 'sumario', com_parecer_economico: 1, consultorias: ['LCAX Economia'] }
  ]);
  const only = async filters => (await queryBase(db, 'cases', { filters })).rows.map(r => r.processo);
  try {
    assert.deepEqual(await only({ highlightConsultancies: ['LCA'], highlightMode: 'only' }), ['A']);
    assert.deepEqual(await only({ highlightConsultancies: ['lca'], highlightMode: 'without' }), ['C', 'B']);
    const totals = await queryBase(db, 'case-totals', { filters: { types: ['AC Sumário'] }, highlight: ['LCA'] });
    assert.equal(totals.highlighted, 1);
    assert.deepEqual(await only({ highlightConsultancies: ['Inexistente'], highlightMode: 'only' }), []);
  } finally { db.close(); }
});

test('the dashboard counts, over the whole base, the cases that fill each field and match each filter option', async () => {
  const db = baseWith([
    { processo: 'A', classe: 'ac', rito: 'sumario', resumo: 'Compra', escritorios: ['X Advogados'], declarado_complexo: 1 },
    { processo: 'B', classe: 'pa', resumo: '', escritorios: [] }
  ]);
  try {
    const { cobertura } = await queryBase(db, 'dashboard');
    assert.equal(cobertura.fields.resumo, 1, 'an empty string is not a value');
    assert.equal(cobertura.fields.escritorios, 1, 'an empty list is not a value');
    assert.equal(cobertura.fields.status_prazo, 0);
    assert.deepEqual(cobertura.types, { 'AC Sumário': 1, 'AC Ordinário': 0, IA: 0, PA: 1 });
    assert.equal(cobertura.risks['Declarado Complexo'], 1);
    assert.equal(cobertura.risks['Com Terceiro Interessado'], 0);
  } finally { db.close(); }
});
