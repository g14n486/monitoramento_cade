"""``processo_relacao``: which processes are linked, as the portal lists them or as a document cites them.

The type is the source's own word. The portal's ``restricted_appendix`` or ``document_moved`` and a citation in the text say that two
processes are related, not that one was incorporated into the other: that needs the act that did it, which no rule reads yet.
"""

import sqlite3

_PORTAL_SQL = """
INSERT INTO consolidado.processo_relacao (id_sei_process, related_process, relation_type, fonte, id_sei_document, page, related_in_base, url)
SELECT DISTINCT c.formatted_number, r.related_formatted_number, r.relation_type, 'portal', '', 0,
       EXISTS (SELECT 1 FROM cases x WHERE x.formatted_number = r.related_formatted_number), r.public_url
FROM related_cases r
JOIN cases c ON c.case_id = r.case_id
JOIN consolidado.processo pr ON pr.id_sei_process = c.formatted_number
"""
_TEXT_SQL = """
INSERT INTO consolidado.processo_relacao (id_sei_process, related_process, relation_type, fonte, id_sei_document, page, related_in_base, url)
SELECT c.formatted_number, t.cited_process, t.kind, 'texto', d.sei_document_id, MIN(COALESCE(t.first_page, 0)),
       EXISTS (SELECT 1 FROM cases x WHERE x.formatted_number = t.cited_process), ''
FROM case_timeline_case_citations t
JOIN case_timeline_documents d ON d.case_id = t.case_id AND d.source_ref = t.document_ref
JOIN cases c ON c.case_id = t.case_id
JOIN consolidado.processo pr ON pr.id_sei_process = c.formatted_number
GROUP BY c.formatted_number, t.cited_process, t.kind, d.sei_document_id
"""


def load_relations(source: sqlite3.Connection) -> None:
    source.execute(_PORTAL_SQL)
    source.execute(_TEXT_SQL)
