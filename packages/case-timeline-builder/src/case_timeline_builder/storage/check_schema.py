"""Tables and views of the checks: what the next stage confirms by reading the context, and the automatic reading the builder already did."""

CHECK_TABLES_DDL = """
-- Checks and verdicts point at an item by its key, the same in every build.
CREATE INDEX IF NOT EXISTS idx_case_timeline_events_key ON case_timeline_events(case_id, event_key);
CREATE INDEX IF NOT EXISTS idx_case_timeline_observations_key ON case_timeline_observations(case_id, observation_key);
-- The automatic reading of the context of what was extracted (``checks.context_checks``): a note beside a value, never a change to it.
-- 'apoia' = the passage has a sign the value is about this case; 'alerta' = a sign it may not be. Derived: replaced with the case.
CREATE TABLE IF NOT EXISTS case_timeline_checks (
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    item_kind TEXT NOT NULL CHECK (item_kind IN ('evento', 'observacao')),
    item_key TEXT NOT NULL,        -- case_timeline_events.event_key or case_timeline_observations.observation_key
    document_ref TEXT NOT NULL,
    page INTEGER NOT NULL,
    check_id TEXT NOT NULL,
    result TEXT NOT NULL CHECK (result IN ('apoia', 'alerta')),
    detail TEXT NOT NULL,
    PRIMARY KEY (case_id, item_kind, item_key, check_id),
    FOREIGN KEY (case_id, document_ref) REFERENCES case_timeline_documents(case_id, source_ref) ON DELETE CASCADE
) STRICT;
"""

CHECK_VIEWS_DDL = """
-- What the next stage confirms by reading the context (a model or a person): what a text rule read, and the owner a CNAE was given.
-- One definition, read by the AI filler (packs, staleness) and by the consolidation. A title or a movement is not here: its proof is the title itself.
CREATE VIEW IF NOT EXISTS v_case_timeline_checkable_items AS
SELECT case_id, 'evento' AS item_kind, event_key AS item_key, document_ref, page, event_type AS item_type, attribute AS field, to_value AS value,
       '' AS subject, excerpt AS passage, trigger_id AS rule, trigger_status AS rule_status
FROM case_timeline_events WHERE source_kind = 'texto_do_documento' AND invalidated_by = '' AND document_ref IS NOT NULL
UNION ALL
SELECT case_id, 'observacao', observation_key, document_ref, page, kind, kind, value, subject_party, context, extractor_id, extractor_status
FROM case_timeline_observations WHERE kind = 'cnae' AND subject_party IS NOT NULL;
"""
