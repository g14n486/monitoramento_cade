"""The screen tables (``tela_*``): what the dashboard shows, written into the consolidated base by ``build``.

The ``painel_*`` views say what each thing is; these tables hold it ready to read, so the dashboard's server answers a page of
cases or a dossier with one indexed lookup and never computes, redacts or joins on a request:
- every field a filter reads is a column of ``tela_caso``; a list (sectors, firms, consultancies) is ``tela_caso_nome``, one row
  per name; ``registro`` is the JSON of what a row of the case table shows;
- ``tela_relatorio`` holds the counts the charts draw, already computed (JSON per entry);
- the dossier is four tables keyed by ``processo``: documents with their category label, movements without logins or e-mails
  (the consolidation tables keep them whole), stages reached or without record, dated events;
- ``tela_custo_ia`` is the use of the model by way of reading (``uso_por_execucao``): additive, so the contract stays; no page shows it yet.
The indexes are created after the rows are in. Plain SQL, as the rest of the base, so it can move to Postgres.
"""

SCREEN_CONTRACT = "3"
SCREEN_TABLES = ("tela_meta", "tela_relatorio", "tela_caso", "tela_caso_nome", "tela_documento", "tela_andamento", "tela_etapa", "tela_evento", "tela_custo_ia")

SCREEN_TABLES_DDL = """
CREATE TABLE tela_meta (chave TEXT NOT NULL PRIMARY KEY, valor TEXT NOT NULL);
CREATE TABLE tela_relatorio (
    secao TEXT NOT NULL,
    ordem INTEGER NOT NULL,
    rotulo TEXT NOT NULL,
    valor TEXT NOT NULL,                 -- JSON
    PRIMARY KEY (secao, ordem)
);
CREATE TABLE tela_caso (
    processo TEXT NOT NULL PRIMARY KEY,  -- the formatted number of the principal process
    ano INTEGER,
    busca TEXT NOT NULL,                 -- normalized as the dashboard normalizes a query
    classe TEXT NOT NULL,                -- lowercase: ac, pa, ia, pp, tcc; empty when unknown
    rito TEXT NOT NULL,
    situacao TEXT NOT NULL,              -- encerrado, em_tramitacao, or empty (nothing proves either)
    status TEXT NOT NULL,
    declarado_complexo INTEGER,          -- 1 or NULL: never 0, an undeclared complexity is unknown
    com_parecer_economico INTEGER,       -- 1 or NULL
    tem_terceiro_interessado INTEGER,    -- NULL: no source yet
    dee INTEGER NOT NULL,
    registro TEXT NOT NULL               -- JSON: the fields of a row of the case table
);
CREATE TABLE tela_caso_nome (
    tipo TEXT NOT NULL,                  -- setor, escritorio, consultoria
    nome TEXT NOT NULL,
    processo TEXT NOT NULL,
    PRIMARY KEY (tipo, nome, processo)
);
CREATE TABLE tela_documento (
    processo TEXT NOT NULL, sei TEXT, titulo TEXT, tipo TEXT, categoria TEXT, data TEXT, unidade TEXT,
    papel_do_autor TEXT, situacao_do_texto TEXT, url TEXT
);
CREATE TABLE tela_andamento (
    processo TEXT NOT NULL, ordem INTEGER, data TEXT, unidade TEXT, unidade_nome TEXT, categoria TEXT, descricao TEXT, sei TEXT
);
CREATE TABLE tela_etapa (
    processo TEXT NOT NULL, ordem INTEGER NOT NULL, titulo TEXT, orgao TEXT, descricao TEXT, data TEXT,
    situacao TEXT NOT NULL,              -- alcancada (with the date and the proof) or sem_registro: never "current" or "pending"
    base TEXT, unidade TEXT, sei TEXT
);
CREATE TABLE tela_evento (
    processo TEXT NOT NULL, tipo TEXT, data TEXT, atributo TEXT, valor TEXT, sei TEXT, pagina INTEGER, trecho TEXT, forca TEXT
);
CREATE TABLE tela_custo_ia (
    execucao TEXT NOT NULL PRIMARY KEY, prompt_version TEXT, modelo TEXT, esforco TEXT, chamadas INTEGER, tokens_entrada INTEGER, tokens_cache_lido INTEGER,
    tokens_saida INTEGER, custo_usd REAL, acerto_do_cache REAL, afirmacoes_validas INTEGER, custo_por_afirmacao_valida REAL
);
"""

SCREEN_INDEXES_DDL = """
CREATE INDEX tela_caso_por_recencia ON tela_caso (ano DESC, processo DESC);
CREATE INDEX tela_caso_nome_por_processo ON tela_caso_nome (processo);
CREATE INDEX tela_documento_por_processo ON tela_documento (processo, data, sei);
CREATE INDEX tela_andamento_por_processo ON tela_andamento (processo, data DESC, ordem DESC);
CREATE INDEX tela_etapa_por_processo ON tela_etapa (processo, ordem);
CREATE INDEX tela_evento_por_processo ON tela_evento (processo, data, tipo);
"""
