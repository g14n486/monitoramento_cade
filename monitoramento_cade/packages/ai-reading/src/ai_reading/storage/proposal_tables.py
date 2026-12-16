"""Own tables, own schema version: nothing here is touched by the builder's rebuilds, and the builder's version is never written."""

import sqlite3

from ai_reading.storage.reading_tables import add_missing_columns, ensure_reading_tables

AI_SCHEMA_VERSION = 7  # 6: the readings by document (reading_tables); 7: the proof of every item (prova, contexto, prova_conferida)
ACCEPTED_TO_MIGRATE = ("5", "6")  # 5 adds the reading tables, 6 their proof columns; older ones need commit 653ba80

# One answer of one producer to one pack. Keyed by case, variable, document and pack (not by the builder's rows, which are rewritten on every
# build) and by who produced it (model or person, effort, runner, code), so the answers of two models to the same pack sit side by side.
_PROPOSALS_TABLE_DDL = """
CREATE TABLE {table} (
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    variable TEXT NOT NULL,
    source_ref TEXT NOT NULL,
    pack_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('valida', 'nome_fora_das_partes', 'rejeitada', 'sem_resposta', 'promovida')),
    answer_json TEXT,
    quote TEXT NOT NULL DEFAULT '',  -- the proof: copied word for word from quote_page, checked on import
    quote_page INTEGER NOT NULL DEFAULT 0,
    contexto TEXT NOT NULL DEFAULT '',  -- what the quote shows, in one sentence (empty for an answer made before it was asked)
    reason TEXT NOT NULL DEFAULT '',
    model TEXT NOT NULL,  -- the label shown to people; for a model answer it equals model_id, for the 5 rows before the producer columns it is free text
    model_id TEXT NOT NULL DEFAULT '',  -- exact model id, empty when a person answered or the row predates the producer columns
    effort TEXT NOT NULL DEFAULT '',
    runner_version TEXT NOT NULL DEFAULT '',
    git_commit TEXT NOT NULL DEFAULT '',  -- the code that asked the question (empty: unknown); the prompt version alone is a manual constant
    code_modified INTEGER NOT NULL DEFAULT 0 CHECK (code_modified IN (0, 1)),
    prompt_version TEXT NOT NULL,
    document_sha256 TEXT NOT NULL,
    builder_logic_hash TEXT NOT NULL,
    imported_at TEXT NOT NULL,
    promoted_by TEXT NOT NULL DEFAULT '',
    promoted_at TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (case_id, variable, source_ref, pack_id, model, effort, runner_version, git_commit, code_modified)
) STRICT
"""
PRODUCER_KEY_COLUMNS = ("model", "effort", "runner_version", "git_commit", "code_modified")

AI_DDL = """
CREATE TABLE IF NOT EXISTS case_ai_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) STRICT;
""" + _PROPOSALS_TABLE_DDL.format(table="IF NOT EXISTS case_ai_proposals") + """;
CREATE INDEX IF NOT EXISTS idx_case_ai_proposals_status ON case_ai_proposals (status, variable);
CREATE INDEX IF NOT EXISTS idx_case_ai_proposals_pack ON case_ai_proposals (case_id, pack_id);
"""


# The model's reading of each citation next to the facts the builder counted. Only valid or confirmed answers; 'promovida' = a person agreed.
# One row per producer: when two models read the same dossier there are two rows (compare them by model); to count citations, pick one.
AI_VIEWS_DDL = """
DROP VIEW IF EXISTS v_case_ai_proposals;
-- Every stored answer and whether it is still current: one definition of "stale", read by ai-reading' listing and by the consolidation.
CREATE VIEW v_case_ai_proposals AS
SELECT a.*,
       CASE WHEN a.source_ref LIKE 'citation:%'  -- a dossier has no single file: it is stale when the builder's logic changed since it was made
            THEN a.builder_logic_hash <> COALESCE((SELECT logic_hash FROM case_timeline_builds ORDER BY started_at DESC LIMIT 1), '')
            WHEN a.variable = 'conferencia'  -- a check is stale when the item is no longer extracted or its document changed
            THEN COALESCE((SELECT a.document_sha256 <> ip.current_file_sha256 FROM v_case_timeline_checkable_items i
                           JOIN case_protocols ip ON ip.case_id = i.case_id AND i.document_ref = 'protocol:' || ip.protocol_number
                           WHERE i.case_id = a.case_id AND i.item_key = a.source_ref LIMIT 1), 1)
            ELSE COALESCE((SELECT a.document_sha256 <> p.current_file_sha256 FROM case_protocols p  -- an item of a document: 'protocol:N#<item key>'
                           WHERE p.case_id = a.case_id
                             AND 'protocol:' || p.protocol_number = CASE WHEN instr(a.source_ref, '#') > 0
                                                                         THEN substr(a.source_ref, 1, instr(a.source_ref, '#') - 1) ELSE a.source_ref END), 1) END AS stale
FROM case_ai_proposals a;
DROP VIEW IF EXISTS v_case_ai_citation_assessments;
CREATE VIEW v_case_ai_citation_assessments AS
SELECT s.case_number, s.citing_class, s.cited_process, s.cited_class, s.same_class, s.related, s.mentions, s.footnote_mentions,
       s.mentions_in_decision_documents, s.cases_citing,
       json_extract(a.answer_json, '$.funcao') AS funcao, json_extract(a.answer_json, '$.materia') AS materia, json_extract(a.answer_json, '$.uso') AS uso,
       a.status, a.quote, a.model, a.model_id, a.effort, a.prompt_version, a.promoted_by, a.imported_at
FROM case_ai_proposals a
JOIN cases c ON c.case_id = a.case_id
JOIN v_case_timeline_precedent_signals s ON s.case_number = c.formatted_number AND 'citation:' || s.cited_process = a.source_ref
WHERE a.variable = 'jurisprudencia' AND a.status IN ('valida', 'promovida');
"""


def ensure_ai_tables(connection: sqlite3.Connection) -> None:
    """Needs the builder's tables first (the assessments view reads its precedent signals).

    Version 5 or 6 moves to 7 by adding the reading tables and the proof columns (ALTER TABLE: nothing stored is rewritten); every older version
    is refused before any table is touched (the real base reached 5 on 14/12/2026, and the migrations from 1 to 4 left the code; commit 653ba80
    still has them).
    """
    connection.execute("CREATE TABLE IF NOT EXISTS case_ai_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) STRICT")
    row = connection.execute("SELECT value FROM case_ai_meta WHERE key = 'schema_version'").fetchone()
    if row is not None and row[0] not in (*ACCEPTED_TO_MIGRATE, str(AI_SCHEMA_VERSION)):
        raise ValueError(f"Tabelas de propostas na versão {row[0]}; esperado {', '.join(ACCEPTED_TO_MIGRATE)} ou {AI_SCHEMA_VERSION}. As migrações de versões anteriores saíram do código:"
                         " migre a base com o commit 653ba80 (qualquer comando do case-timeline-ai-filler, nome da época). As respostas não se refazem de graça: copie a base antes.")
    connection.executescript(AI_DDL)
    add_missing_columns(connection, "case_ai_proposals", ("contexto TEXT NOT NULL DEFAULT ''",))
    connection.executescript(AI_VIEWS_DDL)
    ensure_reading_tables(connection)
    if row is None:
        connection.execute("INSERT INTO case_ai_meta (key, value) VALUES ('schema_version', ?)", (str(AI_SCHEMA_VERSION),))
    elif row[0] != str(AI_SCHEMA_VERSION):
        connection.execute("UPDATE case_ai_meta SET value = ? WHERE key = 'schema_version'", (str(AI_SCHEMA_VERSION),))
    connection.commit()
