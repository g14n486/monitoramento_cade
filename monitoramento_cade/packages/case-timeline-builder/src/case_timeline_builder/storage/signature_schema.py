"""Signatures of each document (version 15): one row per signature, and the drafting and approving unit derived from them."""

from case_timeline_builder.storage.timeline_schema import AUTHOR_ROLES_SQL

SIGNATURE_TABLES_DDL = f"""
CREATE TABLE IF NOT EXISTS case_timeline_document_signatures (
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    sei_document_id TEXT NOT NULL,
    position INTEGER NOT NULL CHECK (position >= 1),  -- 1 = first to sign
    signed_at TEXT NOT NULL,
    unit TEXT NOT NULL,                                -- unit of the movement that records the signature
    signer TEXT NOT NULL,                              -- SEI login printed by the public portal
    role TEXT NOT NULL CHECK (role IN ({AUTHOR_ROLES_SQL})),
    PRIMARY KEY (case_id, sei_document_id, position)
) STRICT;
"""

SIGNATURE_VIEWS_DDL = """
CREATE VIEW IF NOT EXISTS v_case_timeline_document_authorship AS
SELECT s.case_id, s.sei_document_id, COUNT(*) AS signatures,
       f.unit AS drafting_unit, f.role AS drafting_role, l.unit AS approving_unit, l.role AS approving_role, l.signed_at AS approved_at
FROM case_timeline_document_signatures s
JOIN case_timeline_document_signatures f ON f.case_id = s.case_id AND f.sei_document_id = s.sei_document_id AND f.position = 1
JOIN case_timeline_document_signatures l ON l.case_id = s.case_id AND l.sei_document_id = s.sei_document_id
 AND l.position = (SELECT MAX(position) FROM case_timeline_document_signatures m WHERE m.case_id = s.case_id AND m.sei_document_id = s.sei_document_id)
GROUP BY s.case_id, s.sei_document_id;
"""
