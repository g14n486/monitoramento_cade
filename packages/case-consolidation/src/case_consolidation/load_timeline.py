"""``processo_andamento`` and ``caso_evento``: the movements and the dated events, copied from the processing base with the case and
the document they belong to. Loaded after ``processo`` (which says the case of each process) and before ``caso`` (which reads them)."""

import sqlite3

from case_consolidation.evidence_vocabulary import CASE_HEADER, REGISTRATION

_MOVEMENTS_SQL = """
INSERT INTO consolidado.processo_andamento (id_sei_process, ordem, ocorrido_em, unidade, unidade_nome, categoria, descricao, protocolo_citado, id_sei_document)
SELECT c.formatted_number, m.movement_order, m.occurred_at, COALESCE(m.unit, ''), COALESCE(m.unit_name, ''), COALESCE(m.event_category, ''),
       COALESCE(m.description, ''), COALESCE(m.referenced_document_id, ''),
       COALESCE((SELECT p.sei_document_id FROM case_protocols p WHERE p.case_id = m.case_id AND p.protocol_number = m.referenced_document_id
                 ORDER BY p.position LIMIT 1), '')
FROM case_movements m JOIN cases c USING (case_id)
JOIN consolidado.processo pr ON pr.id_sei_process = c.formatted_number
"""
_EVENTS_SQL = """
INSERT INTO consolidado.caso_evento (id_case, id_sei_process, chave, tipo, data, base_da_data, atributo, valor_anterior, valor, fonte, id_sei_document,
                                     pagina, trecho, forca_da_prova, estado_da_regra, invalidado_por)
SELECT pr.id_case, pr.id_sei_process, COALESCE(NULLIF(e.event_key, ''), 'evento:' || e.event_id), e.event_type, COALESCE(e.occurred_on, ''), e.date_basis, COALESCE(e.attribute, ''),
       COALESCE(e.from_value, ''), COALESCE(e.to_value, ''), e.source_kind,
       COALESCE((SELECT d.sei_document_id FROM case_timeline_documents d WHERE d.case_id = e.case_id AND d.source_ref = e.document_ref), ''),
       COALESCE(e.page, 0), COALESCE(e.excerpt, ''), e.evidence_strength, e.trigger_status, COALESCE(e.invalidated_by, '')
FROM case_timeline_events e JOIN cases c USING (case_id)
JOIN consolidado.processo pr ON pr.id_sei_process = c.formatted_number
"""
_REGISTRATION_SQL = """
INSERT INTO consolidado.caso_evento (id_case, id_sei_process, chave, tipo, data, base_da_data, atributo, valor_anterior, valor, fonte, id_sei_document,
                                     pagina, trecho, forca_da_prova, estado_da_regra, invalidado_por)
SELECT id_case, id_sei_process, ?, ?, opened_on, ?, '', '', '', ?, '', 0, '', 'direto', 'observado', ''
FROM consolidado.processo WHERE is_principal = 1 AND opened_on <> ''
"""


def load_movements(source: sqlite3.Connection) -> int:
    return source.execute(_MOVEMENTS_SQL).rowcount


def load_events(source: sqlite3.Connection) -> int:
    """The builder's events, and the registration of each principal process."""
    events = source.execute(_EVENTS_SQL).rowcount
    return events + source.execute(_REGISTRATION_SQL, (REGISTRATION, REGISTRATION, REGISTRATION, CASE_HEADER)).rowcount
