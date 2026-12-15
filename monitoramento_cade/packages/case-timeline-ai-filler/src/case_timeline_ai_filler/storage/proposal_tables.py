"""Own tables, own schema version: nothing here is touched by the builder's rebuilds, and the builder's version is never written."""

import sqlite3

AI_SCHEMA_VERSION = 5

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
    quote TEXT NOT NULL DEFAULT '',
    quote_page INTEGER NOT NULL DEFAULT 0,
    reason TEXT NOT NULL DEFAULT '',
    model TEXT NOT NULL,  -- the label shown to people; for a model answer it equals model_id, for older rows it is free text
    model_id TEXT NOT NULL DEFAULT '',  -- exact model id, empty when a person answered or the row predates version 2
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
-- Every stored answer and whether it is still current: one definition of "stale", read by the filler's listing and by the consolidation.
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


_PRODUCER_COLUMNS = {  # version 2: the exact model, the effort and the runner apart from the label; version 3: the code that asked
    "model_id": "TEXT NOT NULL DEFAULT ''", "effort": "TEXT NOT NULL DEFAULT ''", "runner_version": "TEXT NOT NULL DEFAULT ''",
    "git_commit": "TEXT NOT NULL DEFAULT ''", "code_modified": "INTEGER NOT NULL DEFAULT 0 CHECK (code_modified IN (0, 1))"}


def _add_producer_columns(connection: sqlite3.Connection) -> None:
    """Proposals are durable (an answer cannot be regenerated for free), so a new version alters the table instead of rebuilding it."""
    columns = {r[1] for r in connection.execute("PRAGMA table_info(case_ai_proposals)")}
    for column, definition in _PRODUCER_COLUMNS.items():
        if columns and column not in columns:
            connection.execute(f"ALTER TABLE case_ai_proposals ADD COLUMN {column} {definition}")


def _put_the_producer_in_the_key(connection: sqlite3.Connection) -> None:
    """Version 4: the table is copied into one keyed by producer too. Every row is kept as it is (none can collide: the old key was narrower)."""
    key_columns = {r[1] for r in connection.execute("PRAGMA table_info(case_ai_proposals)") if r[5]}
    if not key_columns or "model" in key_columns:
        return
    columns = ", ".join(r[1] for r in connection.execute("PRAGMA table_info(case_ai_proposals)"))
    connection.commit()
    connection.execute("BEGIN IMMEDIATE")  # explicit: Python's sqlite3 would run the DDL outside any transaction
    try:
        for view in ("v_case_ai_citation_assessments", "v_case_ai_proposals"):  # recreated with the others; a view would block the rename
            connection.execute(f"DROP VIEW IF EXISTS {view}")
        connection.execute(_PROPOSALS_TABLE_DDL.format(table="case_ai_proposals_v4"))
        connection.execute(f"INSERT INTO case_ai_proposals_v4 ({columns}) SELECT {columns} FROM case_ai_proposals")
        connection.execute("DROP TABLE case_ai_proposals")
        connection.execute("ALTER TABLE case_ai_proposals_v4 RENAME TO case_ai_proposals")
    except BaseException:
        connection.rollback()
        raise
    connection.commit()


def ensure_ai_tables(connection: sqlite3.Connection) -> None:
    """Needs the builder's tables first (the assessments view reads its precedent signals)."""
    _add_producer_columns(connection)
    _put_the_producer_in_the_key(connection)  # all or nothing: a failed copy leaves the answers as they were
    connection.executescript(AI_DDL)
    connection.executescript(AI_VIEWS_DDL)
    row = connection.execute("SELECT value FROM case_ai_meta WHERE key = 'schema_version'").fetchone()
    if row is not None and row[0] in ("1", "2", "3", "4"):  # 2 and 3 add producer columns, 4 puts the producer in the key (both above), 5 adds v_case_ai_proposals
        connection.execute("UPDATE case_ai_meta SET value = ? WHERE key = 'schema_version'", (str(AI_SCHEMA_VERSION),))
        connection.commit()
    elif row is None:
        connection.execute("INSERT INTO case_ai_meta (key, value) VALUES ('schema_version', ?)", (str(AI_SCHEMA_VERSION),))
        connection.commit()
    elif row[0] != str(AI_SCHEMA_VERSION):
        raise ValueError(f"Tabelas de propostas na versão {row[0]}; esperado {AI_SCHEMA_VERSION}.")
