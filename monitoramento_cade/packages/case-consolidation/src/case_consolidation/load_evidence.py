"""``evidencia``: for every value on a ficha, the page and the quote that prove it and the execution that found it."""

import sqlite3

from case_consolidation.evidence_vocabulary import COMPLEXITY_EVENT_TYPES, RITE_EVENT_TYPES, sql_list
from case_consolidation.sources import CASE_BUILD_SQL

_DOCUMENT_JOIN = """
JOIN case_timeline_documents d ON d.case_id = {alias}.case_id AND d.source_ref = {alias}.document_ref
JOIN cases c ON c.case_id = {alias}.case_id
JOIN consolidado.processo pr ON pr.id_sei_process = c.formatted_number
"""
# (field, value, page, quote, origin, item key, and the table it is read from, with the filter that selects it)
_SOURCES = (
    ("e.attribute", "e.to_value", "e.page", "e.excerpt", "e.event_type", "e.event_key", "case_timeline_events e",
     f"e.event_type IN ({sql_list(RITE_EVENT_TYPES + COMPLEXITY_EVENT_TYPES)}) AND e.invalidated_by = ''"),
    ("'cnae'", "o.value", "o.page", "o.context", "'observacao:' || o.kind", "o.observation_key", "case_timeline_observations o",
     "(o.kind = 'setor_declarado' OR (o.kind = 'cnae' AND o.subject_party IS NOT NULL))"),
    ("'mercado_relevante'", "CAST(t.hits AS TEXT)", "t.page", "''", "'passagem_do_tema'", "''", "case_timeline_topic_passages t", "t.subject = 'mercado_relevante'"),
    ("'processo_citado'", "m.cited_process", "m.page", "m.excerpt", "'mencao_de_citacao'", "''", "case_timeline_citation_mentions m", "1 = 1"),
)
_COLUMNS = "id_sei_process, id_sei_document, campo, valor, pagina, trecho, origem, id_execucao, item_chave, conferencia, conferida_por"


def load_evidence(source: sqlite3.Connection) -> int:
    """Every value with its proof; each starts ``nao_conferida`` (``load_conferences`` says what was checked)."""
    for field, value, page, quote, origin, key, table, condition in _SOURCES:
        alias = table.split()[1]
        build = CASE_BUILD_SQL.format(case_id=f"{alias}.case_id")
        statement = (f"INSERT INTO consolidado.evidencia ({_COLUMNS}) SELECT c.formatted_number, d.sei_document_id, {field}, {value}, COALESCE({page}, 0),"
                     f" COALESCE({quote}, ''), {origin}, {build}, {key}, 'nao_conferida', '' FROM {table} {_DOCUMENT_JOIN.format(alias=alias)} WHERE {condition}")
        source.execute(statement)
    return source.execute("SELECT COUNT(*) FROM consolidado.evidencia").fetchone()[0]
