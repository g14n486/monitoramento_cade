"""``conferencia``: every reading of an extracted item (automatic, by a model, by a person), and the state it gives each ``evidencia`` row.

Three set-based statements fill the readings and two update the evidence; nothing is read row by row in Python.
An item the processing base marks as checkable (``v_case_timeline_checkable_items``) was read by the automatic checks,
so with no alert and no verdict it is ``sem_alerta``: never ``confirmada``, which only a model or a person gives.
"""

import sqlite3

from case_consolidation.sources import CASE_BUILD_SQL, table_exists

_ITEMS = """
SELECT c.formatted_number AS process, i.item_kind, i.item_key, i.page, i.passage, d.sei_document_id
FROM v_case_timeline_checkable_items i JOIN cases c ON c.case_id = i.case_id
JOIN case_timeline_documents d ON d.case_id = i.case_id AND d.source_ref = i.document_ref
"""
_COLUMNS = "id_case, id_sei_process, id_sei_document, item_tipo, item_chave, pagina, metodo, resultado, conferido_por, detalhe, trecho, id_execucao, atual"

_AUTOMATIC_READINGS = f"""
INSERT INTO consolidado.conferencia ({_COLUMNS})
SELECT pr.id_case, pr.id_sei_process, d.sei_document_id, k.item_kind, k.item_key, k.page, 'contexto', k.result, k.check_id, k.detail,
       COALESCE(i.passage, ''), {CASE_BUILD_SQL.format(case_id="k.case_id")}, 1
FROM case_timeline_checks k
JOIN cases c ON c.case_id = k.case_id
JOIN consolidado.processo pr ON pr.id_sei_process = c.formatted_number
JOIN case_timeline_documents d ON d.case_id = k.case_id AND d.source_ref = k.document_ref
LEFT JOIN v_case_timeline_checkable_items i ON i.case_id = k.case_id AND i.item_key = k.item_key
"""
# A model's verdict, and the person who confirmed it; the item may be gone (an old verdict): it keeps its quote and page.
_VERDICTS = f"""
INSERT INTO consolidado.conferencia ({_COLUMNS})
SELECT a.id_case, a.id_sei_process, COALESCE(i.sei_document_id, ''), COALESCE(i.item_kind, CASE WHEN a.source_ref LIKE 'observacao:%' THEN 'observacao' ELSE 'evento' END),
       a.source_ref, COALESCE(i.page, a.quote_page), {{method}}, json_extract(a.answer_json, '$.veredito'), {{reader}}, a.reason, a.quote, a.id_execucao,
       1 - a.desatualizada
FROM consolidado.proposta_ia a
JOIN consolidado.execucao x ON x.id_execucao = a.id_execucao
LEFT JOIN ({_ITEMS}) i ON i.process = a.id_sei_process AND i.item_key = a.source_ref
WHERE a.variavel = 'conferencia' AND {{condition}}
"""
_MODEL_VERDICTS = _VERDICTS.format(method="'modelo'", reader="COALESCE(NULLIF(x.model_id, ''), x.model_label)",
                                   condition="a.status IN ('valida', 'promovida')")
_PERSON_VERDICTS = _VERDICTS.format(method="'pessoa'", reader="a.promoted_by", condition="a.status = 'promovida'")

_CHECKED_BY_CONTEXT = f"""
UPDATE consolidado.evidencia SET conferencia = 'sem_alerta', conferida_por = 'contexto'
FROM ({_ITEMS}) i WHERE i.process = evidencia.id_sei_process AND i.item_key = evidencia.item_chave
"""
_DECIDED = """
UPDATE consolidado.evidencia SET conferencia = r.conferencia, conferida_por = r.conferida_por
FROM consolidado.item_conferencia r WHERE r.id_sei_process = evidencia.id_sei_process AND r.item_chave = evidencia.item_chave
"""


def load_conferences(source: sqlite3.Connection) -> int:
    """Needs ``processo`` and ``proposta_ia`` loaded; returns how many readings were kept."""
    source.execute(_AUTOMATIC_READINGS)
    if table_exists(source, "case_ai_proposals"):
        source.execute(_MODEL_VERDICTS)
        source.execute(_PERSON_VERDICTS)
    return source.execute("SELECT COUNT(*) FROM consolidado.conferencia").fetchone()[0]


def mark_checked_evidence(source: sqlite3.Connection) -> None:
    """Each value takes the state of its item: checked by the automatic reading, then the deciding reading (``item_conferencia``)."""
    source.execute(_CHECKED_BY_CONTEXT)
    source.execute(_DECIDED)
