"""Own tables, own schema version: nothing here is touched by the builder's rebuilds, and the builder's version is never written."""

import sqlite3

AI_SCHEMA_VERSION = 1

AI_DDL = """
CREATE TABLE IF NOT EXISTS case_ai_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) STRICT;

-- One answer to one pack. Keyed by case, variable, document and pack (not by the builder's rows, which are rewritten on every build).
CREATE TABLE IF NOT EXISTS case_ai_proposals (
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    variable TEXT NOT NULL,
    source_ref TEXT NOT NULL,
    pack_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('valida', 'nome_fora_das_partes', 'rejeitada', 'sem_resposta', 'promovida')),
    answer_json TEXT,
    quote TEXT NOT NULL DEFAULT '',
    quote_page INTEGER NOT NULL DEFAULT 0,
    reason TEXT NOT NULL DEFAULT '',
    model TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    document_sha256 TEXT NOT NULL,
    builder_logic_hash TEXT NOT NULL,
    imported_at TEXT NOT NULL,
    promoted_by TEXT NOT NULL DEFAULT '',
    promoted_at TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (case_id, variable, source_ref, pack_id)
) STRICT;
CREATE INDEX IF NOT EXISTS idx_case_ai_proposals_status ON case_ai_proposals (status, variable);
"""


# The model's reading of each citation next to the facts the builder counted. Only valid or confirmed answers; 'promovida' = a person agreed.
AI_VIEWS_DDL = """
DROP VIEW IF EXISTS v_case_ai_citation_assessments;
CREATE VIEW v_case_ai_citation_assessments AS
SELECT s.case_number, s.citing_class, s.cited_process, s.cited_class, s.same_class, s.related, s.mentions, s.footnote_mentions,
       s.mentions_in_decision_documents, s.cases_citing,
       json_extract(a.answer_json, '$.funcao') AS funcao, json_extract(a.answer_json, '$.materia') AS materia, json_extract(a.answer_json, '$.uso') AS uso,
       a.status, a.quote, a.model, a.prompt_version, a.promoted_by, a.imported_at
FROM case_ai_proposals a
JOIN cases c ON c.case_id = a.case_id
JOIN v_case_timeline_precedent_signals s ON s.case_number = c.formatted_number AND 'citation:' || s.cited_process = a.source_ref
WHERE a.variable = 'jurisprudencia' AND a.status IN ('valida', 'promovida');
"""


def ensure_ai_tables(connection: sqlite3.Connection) -> None:
    """Needs the builder's tables first (the assessments view reads its precedent signals)."""
    connection.executescript(AI_DDL)
    connection.executescript(AI_VIEWS_DDL)
    row = connection.execute("SELECT value FROM case_ai_meta WHERE key = 'schema_version'").fetchone()
    if row is None:
        connection.execute("INSERT INTO case_ai_meta (key, value) VALUES ('schema_version', ?)", (str(AI_SCHEMA_VERSION),))
        connection.commit()
    elif row[0] != str(AI_SCHEMA_VERSION):
        raise ValueError(f"Tabelas de propostas na versão {row[0]}; esperado {AI_SCHEMA_VERSION}.")
