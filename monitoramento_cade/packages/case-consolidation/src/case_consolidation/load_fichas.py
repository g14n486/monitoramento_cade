"""``ficha_documento`` and its lists: one row per collected document, holding only what that document itself says."""

import sqlite3

from case_consolidation.evidence_vocabulary import COMPLEXITY_EVENT_TYPES, DECIDER_OF_EVENT, sql_list

_FICHA_SQL = """
WITH converted AS (SELECT case_id, document_ref, MIN(to_value) AS value, MIN(from_value) AS from_value FROM case_timeline_events
                   WHERE event_type = 'rito_convertido' AND invalidated_by = '' GROUP BY 1, 2),
     adopted AS (SELECT case_id, document_ref, MIN(to_value) AS value FROM case_timeline_events WHERE event_type = 'rito_adotado' AND invalidated_by = '' GROUP BY 1, 2),
     decided AS (SELECT case_id, document_ref, MIN(to_value) AS value, MIN(CASE event_type {decider_of_event} END) AS decisor
                 FROM case_timeline_events WHERE event_type IN ({decision_events}) AND invalidated_by = '' GROUP BY 1, 2),
     requested AS (SELECT case_id, document_ref, MIN(to_value) AS value FROM case_timeline_events WHERE event_type = 'rito_pedido' AND invalidated_by = '' GROUP BY 1, 2)
INSERT INTO consolidado.ficha_documento (id_case, id_sei_process, id_sei_document, document_type, document_kind, document_date, author_role, signatures, drafting_unit, drafting_role,
                                         approving_unit, approving_role, text_status, text_extractor, pages, file_sha256, rito, rito_basis, rito_de, complexidade, resultado, decisor, mercado_relevante, url)
SELECT pr.id_case, c.formatted_number, d.sei_document_id, d.title, d.document_kind, d.document_date, d.author_role, COALESCE(s.signatures, 0),
       COALESCE(s.drafting_unit, ''), COALESCE(s.drafting_role, ''), COALESCE(s.approving_unit, ''), COALESCE(s.approving_role, ''), d.text_status, d.text_extractor, d.pages,
       COALESCE(p.current_file_sha256, ''),
       COALESCE(v.value, a.value, r.value, ''),
       CASE WHEN v.value IS NOT NULL THEN 'convertido' WHEN a.value IS NOT NULL THEN 'adotado' WHEN r.value IS NOT NULL THEN 'pedido' ELSE '' END,
       COALESCE(v.from_value, ''),
       CASE WHEN EXISTS (SELECT 1 FROM case_timeline_events e WHERE e.case_id = d.case_id AND e.document_ref = d.source_ref AND e.event_type IN ({complexity_events})
                         AND e.invalidated_by = '') THEN 'sim' ELSE '' END,
       COALESCE(o.value, ''), COALESCE(o.decisor, ''),
       EXISTS (SELECT 1 FROM case_timeline_topic_passages t WHERE t.case_id = d.case_id AND t.document_ref = d.source_ref AND t.subject = 'mercado_relevante'),
       COALESCE(p.public_url, '')
FROM case_timeline_documents d
JOIN cases c ON c.case_id = d.case_id
JOIN consolidado.processo pr ON pr.id_sei_process = c.formatted_number
LEFT JOIN case_protocols p ON p.case_id = d.case_id AND d.source_ref = 'protocol:' || p.protocol_number
LEFT JOIN v_case_timeline_document_authorship s ON s.case_id = d.case_id AND s.sei_document_id = d.sei_document_id
LEFT JOIN converted v ON v.case_id = d.case_id AND v.document_ref = d.source_ref
LEFT JOIN adopted a ON a.case_id = d.case_id AND a.document_ref = d.source_ref
LEFT JOIN decided o ON o.case_id = d.case_id AND o.document_ref = d.source_ref
LEFT JOIN requested r ON r.case_id = d.case_id AND r.document_ref = d.source_ref
"""
_CITED_SQL = """
INSERT INTO consolidado.ficha_documento_processo_citado
SELECT c.formatted_number, d.sei_document_id, m.cited_process, COUNT(*), COALESCE(SUM(m.in_footnote), 0)
FROM case_timeline_citation_mentions m
JOIN case_timeline_documents d ON d.case_id = m.case_id AND d.source_ref = m.document_ref
JOIN cases c ON c.case_id = m.case_id
JOIN consolidado.processo pr ON pr.id_sei_process = c.formatted_number
GROUP BY c.formatted_number, d.sei_document_id, m.cited_process
"""


def load_fichas(source: sqlite3.Connection) -> int:
    decider_of_event = " ".join(f"WHEN '{event}' THEN '{decider}'" for event, decider in DECIDER_OF_EVENT.items())
    source.execute(_FICHA_SQL.format(complexity_events=sql_list(COMPLEXITY_EVENT_TYPES), decider_of_event=decider_of_event,
                                     decision_events=sql_list(tuple(DECIDER_OF_EVENT))))
    source.execute(_CITED_SQL)
    return source.execute("SELECT COUNT(*) FROM consolidado.ficha_documento").fetchone()[0]
