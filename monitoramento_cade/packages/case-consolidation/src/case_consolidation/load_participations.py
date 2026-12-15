"""``participacao`` (one row per entity or lawyer, relation and party in a document, with page and quote) and ``caso_participacao`` (the same, per case,
with how many documents and when).

Which firm matters is a filter on ``entity_name``, never a column: there may be hundreds of consultancies and law firms. A lawyer named by a power of
attorney is kept even when their firm is in no dictionary (``entity_name`` empty, ``person_name`` and ``person_oab`` set).
"""

import sqlite3

from case_consolidation.sources import CASE_BUILD_SQL, table_exists

_DOCUMENT_LEVEL_SQL = f"""
INSERT INTO consolidado.participacao (id_sei_process, id_sei_document, entity_name, entity_kind, person_name, person_oab, relation, role, party_name, candidatas,
                                      applies_to_case, evidence_strength, referenced_process, page, trecho, id_execucao)
SELECT c.formatted_number, d.sei_document_id, COALESCE(x.entity_name, ''), COALESCE(e.kind, ''), COALESCE(x.person_name, ''), COALESCE(x.person_oab, ''), x.relation, x.role,
       COALESCE(x.party_name, ''), {{candidates}}, x.applies_to_case, x.evidence_strength, COALESCE(x.referenced_process, ''), COALESCE(x.page, 0), COALESCE(x.context, ''),
       {CASE_BUILD_SQL.format(case_id="x.case_id")}
FROM case_timeline_participations x
LEFT JOIN case_timeline_entities e ON e.name = x.entity_name
JOIN case_timeline_documents d ON d.case_id = x.case_id AND d.source_ref = x.document_ref
JOIN cases c ON c.case_id = x.case_id
JOIN consolidado.processo pr ON pr.id_sei_process = c.formatted_number
"""
_CASE_LEVEL_SQL = """
INSERT INTO consolidado.caso_participacao (id_case, entity_name, entity_kind, person_name, person_oab, relation, party_name, documents, first_document_date, last_document_date)
SELECT pr.id_case, x.entity_name, x.entity_kind, x.person_name, MAX(x.person_oab), x.relation, x.party_name, COUNT(DISTINCT x.id_sei_document), MIN(f.document_date),
       MAX(f.document_date)
FROM consolidado.participacao x
JOIN consolidado.processo pr ON pr.id_sei_process = x.id_sei_process
JOIN consolidado.ficha_documento f ON f.id_sei_process = x.id_sei_process AND f.id_sei_document = x.id_sei_document
WHERE x.applies_to_case = 1
GROUP BY pr.id_case, x.entity_name, x.entity_kind, x.person_name, x.relation, x.party_name
"""


_CANDIDATES_SQL = ("(SELECT COALESCE(group_concat(k.party_name, ' | '), '') FROM (SELECT party_name FROM case_timeline_participation_candidates"
                   " WHERE participation_id = x.participation_id ORDER BY party_name) k)")


def load_participations(source: sqlite3.Connection) -> None:
    """A base built before the candidate lists existed has no such table: its mentions have no candidates."""
    candidates = _CANDIDATES_SQL if table_exists(source, "case_timeline_participation_candidates") else "''"
    source.execute(_DOCUMENT_LEVEL_SQL.replace("{candidates}", candidates))
    source.execute(_CASE_LEVEL_SQL)
