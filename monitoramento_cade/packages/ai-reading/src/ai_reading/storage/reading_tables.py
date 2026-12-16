"""Durable tables of the readings by document (plan, 3.2, 3.3 and 5.8): one row per call (or per piece of a long document) and its long lists.

Like the proposals, a reading cannot be regenerated for free, so these tables are never dropped by a rebuild. They are also derived
from the files the runner writes (``<data>/leituras/<sha256>/<versão>/``): ``import-readings`` rebuilds them from there, so losing the
base loses nothing. The consolidation copies them by SQL; comparing two models or two prompts is a join on ``id_leitura``.
"""

import sqlite3

READING_TABLES = ("case_ai_readings", "case_ai_reading_assertions", "case_ai_reading_acts", "case_ai_reading_parties", "case_ai_reading_representation",
                  "case_ai_reading_citations")

READING_DDL = """
CREATE TABLE IF NOT EXISTS case_ai_readings (
    id_leitura TEXT PRIMARY KEY,
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    source_ref TEXT NOT NULL,
    sei_document_id TEXT NOT NULL,
    document_sha256 TEXT NOT NULL,
    text_extractor TEXT NOT NULL,
    context_hash TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    schema_version TEXT NOT NULL,
    familia TEXT NOT NULL,
    orgao TEXT NOT NULL,
    nivel TEXT NOT NULL,
    pedaco INTEGER NOT NULL,
    pedacos INTEGER NOT NULL,
    pack_id TEXT NOT NULL,
    modelo_pedido TEXT NOT NULL,
    modelo_usado TEXT NOT NULL,
    esforco TEXT NOT NULL,
    tokens_entrada INTEGER NOT NULL,
    tokens_cache_criado_5m INTEGER NOT NULL,
    tokens_cache_criado_1h INTEGER NOT NULL,
    tokens_cache_lido INTEGER NOT NULL,
    tokens_saida INTEGER NOT NULL,
    tokens_raciocinio INTEGER NOT NULL,
    caracteres_texto_documento INTEGER NOT NULL,
    custo_usd REAL NOT NULL,
    base_custo TEXT NOT NULL,
    duracao_ms INTEGER NOT NULL,
    duracao_api_ms INTEGER NOT NULL,
    ttft_ms INTEGER NOT NULL,
    turnos INTEGER NOT NULL,
    stop_reason TEXT NOT NULL,
    categoria TEXT NOT NULL,
    categoria_trecho_id INTEGER NOT NULL DEFAULT 0,
    categoria_prova TEXT NOT NULL DEFAULT '',  -- the words of the segment that prove the category; empty for a reading made before proofs were asked
    categoria_prova_conferida INTEGER NOT NULL DEFAULT 0 CHECK (categoria_prova_conferida IN (0, 1)),
    descricao TEXT NOT NULL,  -- a summary of the whole document: it proves nothing
    diligencia_json TEXT NOT NULL,
    motivo TEXT NOT NULL,
    esquema_ok INTEGER NOT NULL CHECK (esquema_ok IN (0, 1)),
    trechos_validos INTEGER NOT NULL,
    trechos_pedidos INTEGER NOT NULL,
    erros_conferencia TEXT NOT NULL,
    git_commit TEXT NOT NULL,
    code_modified INTEGER NOT NULL CHECK (code_modified IN (0, 1)),
    executado_em TEXT NOT NULL,
    importado_em TEXT NOT NULL,
    pasta TEXT NOT NULL
) STRICT;
CREATE INDEX IF NOT EXISTS idx_case_ai_readings_document ON case_ai_readings (case_id, source_ref);
CREATE TABLE IF NOT EXISTS case_ai_reading_assertions (
    id_leitura TEXT NOT NULL REFERENCES case_ai_readings(id_leitura) ON DELETE CASCADE,
    ordem INTEGER NOT NULL, campo TEXT NOT NULL, valor TEXT NOT NULL, trecho_id INTEGER NOT NULL, pagina INTEGER NOT NULL, trecho TEXT NOT NULL,
    verificado INTEGER NOT NULL CHECK (verificado IN (0, 1)),  -- 1: the segment exists in the pack (the proof can be shown)
    -- prova: the words copied from the segment; contexto: what they show, in one sentence; prova_conferida: 1 when the words are in the segment
    prova TEXT NOT NULL DEFAULT '', contexto TEXT NOT NULL DEFAULT '',
    prova_conferida INTEGER NOT NULL DEFAULT 0 CHECK (prova_conferida IN (0, 1)),
    PRIMARY KEY (id_leitura, ordem)
) STRICT;
CREATE TABLE IF NOT EXISTS case_ai_reading_acts (
    id_leitura TEXT NOT NULL REFERENCES case_ai_readings(id_leitura) ON DELETE CASCADE,
    ordem INTEGER NOT NULL, ato TEXT NOT NULL, data TEXT NOT NULL, orgao TEXT NOT NULL, trecho_id INTEGER NOT NULL, pagina INTEGER NOT NULL, trecho TEXT NOT NULL,
    verificado INTEGER NOT NULL CHECK (verificado IN (0, 1)), prova TEXT NOT NULL DEFAULT '', contexto TEXT NOT NULL DEFAULT '',
    prova_conferida INTEGER NOT NULL DEFAULT 0 CHECK (prova_conferida IN (0, 1)),
    PRIMARY KEY (id_leitura, ordem)
) STRICT;
CREATE TABLE IF NOT EXISTS case_ai_reading_parties (
    id_leitura TEXT NOT NULL REFERENCES case_ai_readings(id_leitura) ON DELETE CASCADE,
    ordem INTEGER NOT NULL, nome TEXT NOT NULL, papel TEXT NOT NULL, cnpj TEXT NOT NULL, habilitacao TEXT NOT NULL, trecho_id INTEGER NOT NULL,
    pagina INTEGER NOT NULL, verificado INTEGER NOT NULL CHECK (verificado IN (0, 1)), trecho TEXT NOT NULL DEFAULT '', prova TEXT NOT NULL DEFAULT '', contexto TEXT NOT NULL DEFAULT '',
    prova_conferida INTEGER NOT NULL DEFAULT 0 CHECK (prova_conferida IN (0, 1)),
    PRIMARY KEY (id_leitura, ordem)
) STRICT;
CREATE TABLE IF NOT EXISTS case_ai_reading_representation (
    id_leitura TEXT NOT NULL REFERENCES case_ai_readings(id_leitura) ON DELETE CASCADE,
    ordem INTEGER NOT NULL, parte TEXT NOT NULL, escritorio TEXT NOT NULL, advogado TEXT NOT NULL, oab TEXT NOT NULL, consultoria TEXT NOT NULL,
    consultor TEXT NOT NULL, trecho_id INTEGER NOT NULL, pagina INTEGER NOT NULL, verificado INTEGER NOT NULL CHECK (verificado IN (0, 1)),
    trecho TEXT NOT NULL DEFAULT '', prova TEXT NOT NULL DEFAULT '', contexto TEXT NOT NULL DEFAULT '',
    prova_conferida INTEGER NOT NULL DEFAULT 0 CHECK (prova_conferida IN (0, 1)),
    PRIMARY KEY (id_leitura, ordem)
) STRICT;
CREATE TABLE IF NOT EXISTS case_ai_reading_citations (
    id_leitura TEXT NOT NULL REFERENCES case_ai_readings(id_leitura) ON DELETE CASCADE,
    ordem INTEGER NOT NULL, numero TEXT NOT NULL, relacao TEXT NOT NULL, trecho_id INTEGER NOT NULL, verificado INTEGER NOT NULL CHECK (verificado IN (0, 1)),
    pagina INTEGER NOT NULL DEFAULT 0, trecho TEXT NOT NULL DEFAULT '', prova TEXT NOT NULL DEFAULT '', contexto TEXT NOT NULL DEFAULT '',
    prova_conferida INTEGER NOT NULL DEFAULT 0 CHECK (prova_conferida IN (0, 1)),
    PRIMARY KEY (id_leitura, ordem)
) STRICT;
"""


_PROOF_COLUMNS = ("prova TEXT NOT NULL DEFAULT ''", "contexto TEXT NOT NULL DEFAULT ''",
                  "prova_conferida INTEGER NOT NULL DEFAULT 0 CHECK (prova_conferida IN (0, 1))")
# What version 7 added to the tables of version 6 (the proofs); a base at 6 gets them by ALTER TABLE, with the readings it has kept as they were.
COLUMNS_ADDED_IN_7 = {
    "case_ai_readings": ("categoria_trecho_id INTEGER NOT NULL DEFAULT 0", "categoria_prova TEXT NOT NULL DEFAULT ''",
                         "categoria_prova_conferida INTEGER NOT NULL DEFAULT 0 CHECK (categoria_prova_conferida IN (0, 1))"),
    "case_ai_reading_assertions": _PROOF_COLUMNS,
    "case_ai_reading_acts": _PROOF_COLUMNS,
    "case_ai_reading_parties": ("trecho TEXT NOT NULL DEFAULT ''", *_PROOF_COLUMNS),
    "case_ai_reading_representation": ("trecho TEXT NOT NULL DEFAULT ''", *_PROOF_COLUMNS),
    "case_ai_reading_citations": ("pagina INTEGER NOT NULL DEFAULT 0", "trecho TEXT NOT NULL DEFAULT ''", *_PROOF_COLUMNS),
}


def ensure_reading_tables(connection: sqlite3.Connection) -> None:
    connection.executescript(READING_DDL)
    for table, columns in COLUMNS_ADDED_IN_7.items():
        add_missing_columns(connection, table, columns)


def add_missing_columns(connection: sqlite3.Connection, table: str, columns: tuple[str, ...]) -> None:
    present = {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
    for column in columns:
        if column.split()[0] not in present:
            connection.execute(f"ALTER TABLE {table} ADD COLUMN {column}")
