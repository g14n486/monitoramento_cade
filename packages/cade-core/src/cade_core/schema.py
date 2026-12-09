"""Unified STRICT SQLite schema and overview view."""

SCHEMA_VERSION = 1

SCHEMA_DDL = """
CREATE TABLE IF NOT EXISTS cases (
    case_id INTEGER PRIMARY KEY AUTOINCREMENT,
    normalized_number TEXT NOT NULL UNIQUE,
    formatted_number TEXT NOT NULL UNIQUE,
    sei_case_id TEXT NOT NULL DEFAULT '',
    sei_type_code TEXT NOT NULL DEFAULT '',
    sei_type_label TEXT NOT NULL DEFAULT '',
    specification TEXT NOT NULL DEFAULT '',
    subjects TEXT NOT NULL DEFAULT '',
    case_status TEXT NOT NULL DEFAULT 'active',
    registration_date TEXT NOT NULL DEFAULT '',
    inclusion_date TEXT NOT NULL DEFAULT '',
    unit TEXT NOT NULL DEFAULT '',
    unit_name TEXT NOT NULL DEFAULT '',
    public_url TEXT NOT NULL,
    search_url TEXT NOT NULL DEFAULT '',
    is_case_page_collected INTEGER NOT NULL DEFAULT 0,
    case_page_sha256 TEXT NOT NULL DEFAULT '',
    case_page_cache_path TEXT NOT NULL DEFAULT '',
    case_page_captured_at REAL NOT NULL DEFAULT 0,
    first_seen_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
) STRICT;

CREATE INDEX IF NOT EXISTS idx_cases_type ON cases(sei_type_label);
CREATE INDEX IF NOT EXISTS idx_cases_registration_date ON cases(registration_date);
CREATE TABLE IF NOT EXISTS case_interested_parties (
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    party_name TEXT NOT NULL,
    PRIMARY KEY (case_id, position)
) STRICT;

CREATE TABLE IF NOT EXISTS case_attributes (
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    attr_name TEXT NOT NULL,
    attr_value TEXT NOT NULL,
    PRIMARY KEY (case_id, attr_name)
) STRICT;

CREATE TABLE IF NOT EXISTS related_cases (
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    related_normalized_number TEXT NOT NULL,
    related_formatted_number TEXT NOT NULL,
    relation_type TEXT NOT NULL,
    public_url TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (case_id, related_normalized_number, relation_type)
) STRICT;

CREATE TABLE IF NOT EXISTS case_external_accesses (
    access_id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    recipient_name TEXT NOT NULL,
    email TEXT NOT NULL DEFAULT '',
    email_domain TEXT NOT NULL DEFAULT '',
    access_status TEXT NOT NULL DEFAULT 'granted',
    occurred_at TEXT NOT NULL DEFAULT '',
    UNIQUE (case_id, recipient_name, email, access_status, occurred_at)
) STRICT;

CREATE TABLE IF NOT EXISTS case_protocols (
    protocol_id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    protocol_number TEXT NOT NULL,
    sei_document_id TEXT NOT NULL DEFAULT '',
    document_type TEXT NOT NULL DEFAULT '',
    document_date TEXT NOT NULL DEFAULT '',
    registration_date TEXT NOT NULL DEFAULT '',
    unit TEXT NOT NULL DEFAULT '',
    unit_name TEXT NOT NULL DEFAULT '',
    access_status TEXT NOT NULL CHECK (access_status IN ('public', 'restricted', 'related_case', 'missing_url')),
    access_detail TEXT NOT NULL DEFAULT '',
    is_cancelled INTEGER NOT NULL DEFAULT 0,
    public_url TEXT NOT NULL DEFAULT '',
    current_file_sha256 TEXT NOT NULL DEFAULT '',
    current_file_path TEXT NOT NULL DEFAULT '',
    current_file_format TEXT NOT NULL DEFAULT '',
    downloaded_at TEXT NOT NULL DEFAULT '',
    first_seen_at TEXT NOT NULL,
    UNIQUE (case_id, protocol_number)
) STRICT;

CREATE TABLE IF NOT EXISTS protocol_files (
    file_id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    sei_document_id TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    file_format TEXT NOT NULL,
    byte_size INTEGER NOT NULL,
    relative_path TEXT NOT NULL,
    source_url TEXT NOT NULL,
    captured_at TEXT NOT NULL,
    UNIQUE (case_id, sei_document_id, sha256)
) STRICT;

CREATE TABLE IF NOT EXISTS case_movements (
    movement_id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    movement_order INTEGER NOT NULL,
    sei_movement_id TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    unit TEXT NOT NULL DEFAULT '',
    unit_name TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL,
    event_category TEXT NOT NULL DEFAULT '',
    referenced_document_id TEXT NOT NULL DEFAULT '',
    first_seen_at TEXT NOT NULL,
    UNIQUE (case_id, sei_movement_id)
) STRICT;

CREATE INDEX IF NOT EXISTS idx_case_movements_occurred_at ON case_movements(case_id, occurred_at);

CREATE TABLE IF NOT EXISTS collection_runs (
    run_id TEXT PRIMARY KEY,
    source_name TEXT NOT NULL,
    command_name TEXT NOT NULL,
    scope_key TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('running', 'completed', 'completed_with_errors', 'paused_by_source')),
    started_at TEXT NOT NULL,
    finished_at TEXT NOT NULL DEFAULT '',
    log_path TEXT NOT NULL DEFAULT '',
    windows_succeeded INTEGER NOT NULL DEFAULT 0,
    windows_failed INTEGER NOT NULL DEFAULT 0,
    cases_discovered INTEGER NOT NULL DEFAULT 0,
    case_pages_collected INTEGER NOT NULL DEFAULT 0,
    case_pages_reused INTEGER NOT NULL DEFAULT 0,
    case_pages_failed INTEGER NOT NULL DEFAULT 0,
    documents_downloaded INTEGER NOT NULL DEFAULT 0,
    documents_reused INTEGER NOT NULL DEFAULT 0,
    documents_restricted INTEGER NOT NULL DEFAULT 0,
    documents_failed INTEGER NOT NULL DEFAULT 0
) STRICT;

CREATE TABLE IF NOT EXISTS collection_errors (
    error_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL REFERENCES collection_runs(run_id) ON DELETE CASCADE,
    stage TEXT NOT NULL,
    target TEXT NOT NULL,
    error_type TEXT NOT NULL,
    message TEXT NOT NULL,
    diagnostic_cache_path TEXT NOT NULL DEFAULT '',
    occurred_at TEXT NOT NULL
) STRICT;

CREATE TABLE IF NOT EXISTS search_checkpoints (
    run_id TEXT NOT NULL REFERENCES collection_runs(run_id) ON DELETE CASCADE,
    window_key TEXT NOT NULL,
    next_first_index INTEGER NOT NULL,
    next_url TEXT NOT NULL DEFAULT '',
    expected_total INTEGER NOT NULL DEFAULT 0,
    discovered_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL CHECK (status IN ('in_progress', 'completed', 'empty_confirmed', 'failed')),
    last_error TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL,
    PRIMARY KEY (run_id, window_key)
) STRICT;

CREATE TABLE IF NOT EXISTS run_window_cases (
    run_id TEXT NOT NULL REFERENCES collection_runs(run_id) ON DELETE CASCADE,
    window_key TEXT NOT NULL,
    normalized_number TEXT NOT NULL,
    PRIMARY KEY (run_id, window_key, normalized_number)
) STRICT;

CREATE TABLE IF NOT EXISTS source_controls (
    source_name TEXT PRIMARY KEY,
    host TEXT NOT NULL,
    next_allowed_epoch REAL NOT NULL DEFAULT 0,
    suspended_reason TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
) STRICT;

CREATE VIEW IF NOT EXISTS v_case_overview AS
WITH party_counts AS (
    SELECT case_id, COUNT(*) AS party_count FROM case_interested_parties GROUP BY case_id
),
protocol_counts AS (
    SELECT
        case_id,
        COUNT(*) AS total_protocol_count,
        SUM(CASE WHEN access_status = 'public' THEN 1 ELSE 0 END) AS public_protocol_count,
        SUM(CASE WHEN access_status = 'public' AND current_file_sha256 <> '' THEN 1 ELSE 0 END) AS downloaded_protocol_count,
        SUM(CASE WHEN access_status = 'restricted' THEN 1 ELSE 0 END) AS restricted_protocol_count
    FROM case_protocols GROUP BY case_id
),
movement_counts AS (
    SELECT case_id, COUNT(*) AS movement_count FROM case_movements GROUP BY case_id
)
SELECT
    c.case_id, c.normalized_number, c.formatted_number, c.sei_case_id,
    c.sei_type_code, c.sei_type_label, c.specification, c.subjects, c.case_status,
    c.registration_date, c.inclusion_date, c.unit, c.unit_name, c.public_url,
    c.is_case_page_collected,
    COALESCE(pc.party_count, 0) AS party_count,
    COALESCE(prc.total_protocol_count, 0) AS total_protocol_count,
    COALESCE(prc.public_protocol_count, 0) AS public_protocol_count,
    COALESCE(prc.downloaded_protocol_count, 0) AS downloaded_protocol_count,
    COALESCE(prc.restricted_protocol_count, 0) AS restricted_protocol_count,
    COALESCE(mc.movement_count, 0) AS movement_count
FROM cases c
LEFT JOIN party_counts pc ON pc.case_id = c.case_id
LEFT JOIN protocol_counts prc ON prc.case_id = c.case_id
LEFT JOIN movement_counts mc ON mc.case_id = c.case_id;
"""
