// A consolidated base in memory with the screen tables (tela_*) as `case-consolidation build` writes them
// (monitoramento_cade, packages/case-consolidation/src/case_consolidation/screen/schema.py). The test over the real base
// (consolidated-base.test.js) catches any drift between this copy and the schema.
import { DatabaseSync } from 'node:sqlite';
import { baseFromDatabase } from '../server/consolidated-base.js';

export const SCREEN_SCHEMA = `
CREATE TABLE tela_meta (chave TEXT NOT NULL PRIMARY KEY, valor TEXT NOT NULL);
CREATE TABLE tela_relatorio (secao TEXT NOT NULL, ordem INTEGER NOT NULL, rotulo TEXT NOT NULL, valor TEXT NOT NULL, PRIMARY KEY (secao, ordem));
CREATE TABLE tela_caso (processo TEXT NOT NULL PRIMARY KEY, ano INTEGER, busca TEXT NOT NULL, classe TEXT NOT NULL, rito TEXT NOT NULL,
  situacao TEXT NOT NULL, status TEXT NOT NULL, declarado_complexo INTEGER, com_parecer_economico INTEGER, tem_terceiro_interessado INTEGER,
  dee INTEGER NOT NULL, registro TEXT NOT NULL);
CREATE TABLE tela_caso_nome (tipo TEXT NOT NULL, nome TEXT NOT NULL, processo TEXT NOT NULL, PRIMARY KEY (tipo, nome, processo));
CREATE TABLE tela_documento (processo TEXT NOT NULL, sei TEXT, titulo TEXT, tipo TEXT, categoria TEXT, data TEXT, unidade TEXT,
  papel_do_autor TEXT, situacao_do_texto TEXT, url TEXT);
CREATE TABLE tela_andamento (processo TEXT NOT NULL, ordem INTEGER, data TEXT, unidade TEXT, unidade_nome TEXT, categoria TEXT, descricao TEXT, sei TEXT);
CREATE TABLE tela_etapa (processo TEXT NOT NULL, ordem INTEGER NOT NULL, titulo TEXT, orgao TEXT, descricao TEXT, data TEXT, situacao TEXT NOT NULL,
  base TEXT, unidade TEXT, sei TEXT);
CREATE TABLE tela_evento (processo TEXT NOT NULL, tipo TEXT, data TEXT, atributo TEXT, valor TEXT, sei TEXT, pagina INTEGER, trecho TEXT, forca TEXT);
CREATE TABLE tela_custo_ia (execucao TEXT NOT NULL PRIMARY KEY, prompt_version TEXT, modelo TEXT, esforco TEXT, chamadas INTEGER, tokens_entrada INTEGER,
  tokens_cache_lido INTEGER, tokens_saida INTEGER, custo_usd REAL, acerto_do_cache REAL, afirmacoes_validas INTEGER, custo_por_afirmacao_valida REAL);
`;

const NAME_FIELDS = { setor: 'setores', escritorio: 'escritorios', consultoria: 'consultorias' };
const DOSSIER_COLUMNS = {
  tela_documento: ['processo', 'sei', 'titulo', 'tipo', 'categoria', 'data', 'unidade', 'papel_do_autor', 'situacao_do_texto', 'url'],
  tela_andamento: ['processo', 'ordem', 'data', 'unidade', 'unidade_nome', 'categoria', 'descricao', 'sei'],
  tela_etapa: ['processo', 'ordem', 'titulo', 'orgao', 'descricao', 'data', 'situacao', 'base', 'unidade', 'sei'],
  tela_evento: ['processo', 'tipo', 'data', 'atributo', 'valor', 'sei', 'pagina', 'trecho', 'forca']
};

// cases: partial case records; report: [secao, ordem, rotulo, valor]; dossier: { tela_documento: [{...}], ... }.
export function baseWith(cases = [], report = [], dossier = {}) {
  const database = new DatabaseSync(':memory:');
  database.exec(SCREEN_SCHEMA);
  const insertCase = database.prepare('INSERT INTO tela_caso VALUES (?,?,?,?,?,?,?,?,?,?,?,?)');
  const insertName = database.prepare('INSERT INTO tela_caso_nome VALUES (?,?,?)');
  for (const partial of cases) {
    const record = { ano: 2026, classe: 'ac', rito: '', partes: [], setores: [], escritorios: [], consultorias: [], ...partial };
    insertCase.run(record.processo, record.ano, partial.busca ?? [record.processo, ...record.partes].join(' ').toLowerCase(), record.classe, record.rito,
      record.situacao ?? '', record.status ?? '', record.declarado_complexo ?? null, record.com_parecer_economico ?? null,
      record.tem_terceiro_interessado ?? null, record.dee ? 1 : 0, JSON.stringify(record));
    for (const [kind, field] of Object.entries(NAME_FIELDS)) {
      for (const name of record[field]) insertName.run(kind, name, record.processo);
    }
  }
  const insertReport = database.prepare('INSERT INTO tela_relatorio VALUES (?,?,?,?)');
  for (const [section, order, label, value] of report) insertReport.run(section, order, label, JSON.stringify(value));
  for (const [table, rows] of Object.entries(dossier)) {
    const columns = DOSSIER_COLUMNS[table];
    const insert = database.prepare(`INSERT INTO ${table} (${columns.join(',')}) VALUES (${columns.map(() => '?').join(',')})`);
    for (const row of rows) insert.run(...columns.map(column => row[column] ?? null));
  }
  return baseFromDatabase(database);
}
