"""Indexes on the foreign keys a rebuild deletes through.

A build replaces a case by deleting its documents and parties; ``ON DELETE CASCADE`` then looks up the child rows of each
deleted parent. Without an index on the child's key that lookup scans the whole child table, so the cost of rebuilding one
case grows with the size of the base (measured: ~30 s per case at 1,000 cases, 8 ms with the index). Created after every table.
"""

FOREIGN_KEY_INDEXES_DDL = """
CREATE INDEX IF NOT EXISTS idx_case_timeline_events_document ON case_timeline_events(case_id, document_ref);
CREATE INDEX IF NOT EXISTS idx_case_timeline_party_roles_document ON case_timeline_party_roles(case_id, document_ref);
CREATE INDEX IF NOT EXISTS idx_case_timeline_observations_party ON case_timeline_observations(case_id, subject_party);
CREATE INDEX IF NOT EXISTS idx_case_timeline_observation_candidates_party ON case_timeline_observation_candidates(case_id, party_name);
CREATE INDEX IF NOT EXISTS idx_case_timeline_case_citations_document ON case_timeline_case_citations(case_id, document_ref);
CREATE INDEX IF NOT EXISTS idx_case_timeline_checks_document ON case_timeline_checks(case_id, document_ref);
"""
