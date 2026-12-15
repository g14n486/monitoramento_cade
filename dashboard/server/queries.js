// The routes the dashboard asks for, answered from the screen tables (tela_*) of the consolidated base. Every filter is a
// column of tela_caso or a name of tela_caso_nome: no filter parses the JSON record, which is read only for the rows answered.
import { namesMatch } from '../src/analytics/formatters.js';

const PAGE_SIZE = 20;

export class UnknownRouteError extends Error {}
export class CaseNotFoundError extends Error {}

const DASHBOARD_SECTIONS = Object.freeze([
  'base', 'meses', 'universo', 'situacao_classe', 'atuacao_filtros', 'indicadores_atuacao_consultoria', 'casos', 'escritorios_serie',
  'cnae', 'cnae_serie', 'natureza', 'natureza_n', 'matriz_req_esc', 'top_requerentes', 'complexos', 'dee', 'metodologia_contagem'
]);

const TYPE_SQL_CLAUSES = Object.freeze({
  'AC Sumário': "(classe = 'ac' AND rito = 'sumario')",
  'AC Ordinário': "(classe = 'ac' AND rito = 'ordinario')",
  IA: "classe = 'ia'",
  PA: "classe = 'pa'"
});

const RISK_SQL_CLAUSES = Object.freeze({
  'Declarado Complexo': 'declarado_complexo = 1',
  'Com Parecer Econômico': 'com_parecer_economico = 1',
  'Com Terceiro Interessado': 'tem_terceiro_interessado = 1',
  'Atuação do DEE': 'dee = 1'
});

// Fields of the case record the panel shows. A field that no case fills is hidden, not drawn as "—". Counted over the
// whole base, never over a filtered selection, so nothing appears or vanishes as filters change.
const COVERED_SCALARS = Object.freeze([
  'rito', 'data_decisao', 'resultado', 'duracao_dias', 'status_prazo', 'no_prazo',
  'tem_terceiro_interessado', 'resumo', 'declarado_complexo', 'com_parecer_economico'
]);
const COVERED_LISTS = Object.freeze(['partes', 'escritorios', 'consultorias', 'setores']);

export async function queryBase(base, route, { q = '', offset = 0, limit = PAGE_SIZE, number, filters, parties = [], company = '', highlight = [] } = {}) {
  switch (route) {
    case 'dashboard': return dashboardBundle(base);
    case 'cases': return searchCases(base, q, offset, filters, limit);
    case 'case-totals': return caseTotals(base, filters, highlight);
    case 'related-cases': return relatedActiveCases(base, { number, parties, limit: limit || 40 });
    case 'company-cases': return companyCases(base, { company, limit: limit || 500 });
    case 'dossier': return dossier(base, number);
    default: throw new UnknownRouteError(`Consulta desconhecida: ${route}.`);
  }
}

// ==================== Report ====================

function reportSections(base, sections) {
  const result = Object.fromEntries(sections.map(name => [name, {}]));
  const placeholders = sections.map(() => '?').join(',');
  const sql = `SELECT secao, rotulo, valor FROM tela_relatorio WHERE secao IN (${placeholders}) ORDER BY ordem`;
  for (const { secao, rotulo, valor } of base.rows(sql, sections)) result[secao][rotulo] = JSON.parse(valor);
  return result;
}

function reportSection(base, section, labelClause) {
  const entries = {};
  for (const { rotulo, valor } of base.rows(`SELECT rotulo, valor FROM tela_relatorio WHERE secao = ? AND ${labelClause} ORDER BY ordem`, [section])) {
    entries[rotulo] = JSON.parse(valor);
  }
  return entries;
}

function dashboardBundle(base) {
  return {
    ...reportSections(base, DASHBOARD_SECTIONS),
    prazos_analise: reportSection(base, 'prazos_analise', "rotulo != 'processos'"),
    reunioes: reportSection(base, 'reunioes', "rotulo != 'pendencias_leitura'"),
    bancas_filtros: reportSection(base, 'bancas_filtros', "rotulo = 'todos__todos__todos'"),
    matriz_bancas_filtros: reportSection(base, 'matriz_bancas_filtros', "rotulo = 'todos__todos__todos'"),
    casesTotal: base.rows('SELECT count(*) AS total FROM tela_caso')[0].total,
    cobertura: coverage(base)
  };
}

function coverage(base) {
  const scalar = field => `sum(CASE WHEN coalesce(json_extract(registro,'$.${field}'),'') != '' THEN 1 ELSE 0 END) AS "${field}"`;
  const list = field => `sum(CASE WHEN coalesce(json_array_length(registro,'$.${field}'),0) > 0 THEN 1 ELSE 0 END) AS "${field}"`;
  const fields = base.rows(`SELECT ${[...COVERED_SCALARS.map(scalar), ...COVERED_LISTS.map(list)].join(', ')} FROM tela_caso`)[0];
  const count = clause => base.rows(`SELECT count(*) AS n FROM tela_caso WHERE ${clause}`)[0].n;
  const tally = clauses => Object.fromEntries(Object.entries(clauses).map(([label, clause]) => [label, count(clause)]));
  return { fields: { ...fields }, types: tally(TYPE_SQL_CLAUSES), risks: tally(RISK_SQL_CLAUSES) };
}

// ==================== Case filters ====================

export function normalizeSearchTerm(term) {
  return String(term || '')
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, ' ')
    .trim();
}

function namesOfKind(values) {
  return `SELECT processo FROM tela_caso_nome WHERE tipo = ? AND nome IN (${values.map(() => '?').join(',')})`;
}

// The consultancies a highlight asks for, as the base names them: the few distinct ones are matched here, so the filter
// itself stays an exact lookup on the key of tela_caso_nome.
function consultanciesNamed(base, names) {
  if (!names.length) return [];
  const known = base.rows("SELECT DISTINCT nome FROM tela_caso_nome WHERE tipo = 'consultoria'").map(row => row.nome);
  return known.filter(candidate => names.some(name => namesMatch(candidate, name)));
}

class CaseFilter {
  constructor() {
    this.conditions = [];
    this.parameters = [];
  }

  where(condition, ...parameters) {
    this.conditions.push(condition);
    this.parameters.push(...parameters);
  }

  named(kind, values) {
    if (Array.isArray(values) && values.length) this.where(`processo IN (${namesOfKind(values)})`, kind, ...values);
  }

  get sql() {
    return this.conditions.length ? this.conditions.join(' AND ') : '1';
  }
}

function companyCondition(filter, companyName) {
  const term = normalizeSearchTerm(companyName) || String(companyName || '').trim().toLowerCase();
  if (term) filter.where('instr(busca, ?) > 0', term);
}

function highlightCondition(base, filter, filters) {
  const asked = Array.isArray(filters.highlightConsultancies) ? filters.highlightConsultancies : [];
  if (!asked.length || !['only', 'without'].includes(filters.highlightMode)) return;
  const highlights = consultanciesNamed(base, asked);
  if (filters.highlightMode === 'only') {
    if (highlights.length) filter.named('consultoria', highlights);
    else filter.where('0');
    return;
  }
  filter.where('com_parecer_economico = 1');
  if (highlights.length) filter.where(`processo NOT IN (${namesOfKind(highlights)})`, 'consultoria', ...highlights);
}

function caseFilter(base, text, filters = {}) {
  const filter = new CaseFilter();
  filter.where('instr(busca, ?) > 0', text);
  const columns = { period: 'ano', caseClass: 'classe', rite: "coalesce(nullif(rito,''),'sem_rito')" };
  for (const [key, expression] of Object.entries(columns)) {
    if (filters[key] && filters[key] !== 'todos') filter.where(`${expression} = ?`, filters[key]);
  }
  const typeClauses = (filters.types || []).map(type => TYPE_SQL_CLAUSES[type]).filter(Boolean);
  if (typeClauses.length) filter.where(`(${typeClauses.join(' OR ')})`);
  for (const risk of filters.risks || []) if (RISK_SQL_CLAUSES[risk]) filter.where(RISK_SQL_CLAUSES[risk]);
  if (filters.onlyEconomic) filter.where('com_parecer_economico = 1');
  if (filters.onlyComplex) filter.where('declarado_complexo = 1');
  if (filters.onlyThirdParty) filter.where('tem_terceiro_interessado = 1');
  if (filters.onlyDee) filter.where('dee = 1');
  if (Array.isArray(filters.processNumbers)) {
    if (filters.processNumbers.length) filter.where(`processo IN (${filters.processNumbers.map(() => '?').join(',')})`, ...filters.processNumbers);
    else filter.where('0');
  }
  if (filters.company) companyCondition(filter, filters.company);
  filter.named('setor', filters.sectors);
  filter.named('escritorio', filters.firms);
  highlightCondition(base, filter, filters);
  return filter;
}

const records = rows => rows.map(({ registro }) => JSON.parse(registro));

// ==================== Case routes ====================

function searchCases(base, term, offset, filters = {}, limit = PAGE_SIZE) {
  const text = normalizeSearchTerm(term);
  if (String(term).trim() && !text) return { total: 0, rows: [] };
  const filter = caseFilter(base, text, filters);
  const [{ total }] = base.rows(`SELECT count(*) AS total FROM tela_caso WHERE ${filter.sql}`, filter.parameters);
  if (!limit) return { total, rows: [] };
  const rows = base.rows(`SELECT registro FROM tela_caso WHERE ${filter.sql} ORDER BY ano DESC, processo DESC LIMIT ? OFFSET ?`,
    [...filter.parameters, limit, offset]);
  return { total, rows: records(rows) };
}

// The indicators of the summary for the filters chosen: counted over the cases of the base, never scaled from the totals.
function caseTotals(base, filters = {}, asked = []) {
  const filter = caseFilter(base, '', filters);
  const highlight = consultanciesNamed(base, asked);
  const highlighted = highlight.length ? `processo IN (${namesOfKind(highlight)})` : '0';
  const [totals] = base.rows(`
    SELECT count(*) AS cases, coalesce(sum(json_extract(registro,'$.n_documentos')),0) AS documents,
           coalesce(sum(com_parecer_economico),0) AS withOpinion, coalesce(sum(${highlighted}),0) AS highlighted
    FROM tela_caso WHERE ${filter.sql}`, highlight.length ? ['consultoria', ...highlight, ...filter.parameters] : filter.parameters);
  return { ...totals };
}

function relatedActiveCases(base, { number, parties = [], limit }) {
  const terms = (parties || []).map(normalizeSearchTerm).filter(Boolean);
  if (!terms.length) return { rows: [] };
  const rows = base.rows(`
    SELECT registro FROM tela_caso
    WHERE processo != ? AND situacao = 'em_tramitacao' AND (${terms.map(() => 'instr(busca, ?) > 0').join(' OR ')})
    ORDER BY ano DESC, processo DESC LIMIT ?`, [String(number || ''), ...terms, limit]);
  return { rows: records(rows) };
}

function companyCases(base, { company, limit }) {
  if (!String(company).trim()) return { rows: [] };
  const filter = new CaseFilter();
  companyCondition(filter, company);
  const rows = base.rows(`SELECT registro FROM tela_caso WHERE ${filter.sql} ORDER BY ano DESC, processo DESC LIMIT ?`, [...filter.parameters, limit]);
  return { rows: records(rows) };
}

// ==================== Dossier ====================

const DOSSIER_SQL = Object.freeze({
  documents: `SELECT sei, titulo, tipo, categoria AS category, data, unidade, papel_do_autor, situacao_do_texto, url
              FROM tela_documento WHERE processo = ? ORDER BY data, sei`,
  movements: `SELECT data, unidade, unidade_nome, categoria, descricao, sei
              FROM tela_andamento WHERE processo = ? ORDER BY data DESC, ordem DESC`,
  stages: `SELECT ordem, titulo AS title, orgao, descricao AS desc, data AS date, situacao AS status, base, unidade AS unit, sei
           FROM tela_etapa WHERE processo = ? ORDER BY ordem`,
  events: `SELECT tipo, data, atributo, valor, sei, pagina, trecho, forca
           FROM tela_evento WHERE processo = ? ORDER BY data, tipo`
});

function dossier(base, number) {
  const [found] = base.rows('SELECT registro FROM tela_caso WHERE processo = ?', [number]);
  if (!found) throw new CaseNotFoundError(`Processo ${number} não está na base.`);
  const rowsOf = sql => base.rows(sql, [number]).map(row => ({ ...row }));
  const etapas = rowsOf(DOSSIER_SQL.stages).map(({ sei, ...stage }) => ({ ...stage, docs: stage.status === 'alcancada' && sei ? [`SEI ${sei}`] : [] }));
  return {
    case: { ...JSON.parse(found.registro), andamentos: rowsOf(DOSSIER_SQL.movements), etapas, eventos: rowsOf(DOSSIER_SQL.events) },
    documents: rowsOf(DOSSIER_SQL.documents)
  };
}
