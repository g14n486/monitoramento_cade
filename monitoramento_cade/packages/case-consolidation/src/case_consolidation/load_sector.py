"""``processo_cnae``: the sector of a process, only from what is declared in the edital or has a company proven to own it.

A CNAE read in a document with no proven owner (421 of 555 in the real base) may belong to a third party or a competitor, so it is
not a sector of the case. It stays in the processing base, and the quote of every CNAE that is kept is in ``evidencia``.
Each code also carries its division (first two digits) and section, from the builder's reference table, so "same sector" can be asked
at a coarser level than the exact code.
"""

import sqlite3

_INSERT = """
INSERT INTO consolidado.processo_cnae (id_sei_process, cnae, origem, subject_party, documents, cnae_divisao, cnae_secao, cnae_secao_nome)
SELECT c.formatted_number, o.value, {origin}, {owner}, COUNT(DISTINCT d.sei_document_id), substr(o.value, 1, 2), COALESCE(s.section, ''), COALESCE(s.name, '')
FROM case_timeline_observations o
JOIN case_timeline_documents d ON d.case_id = o.case_id AND d.source_ref = o.document_ref
JOIN cases c ON c.case_id = o.case_id
JOIN consolidado.processo pr ON pr.id_sei_process = c.formatted_number
LEFT JOIN case_timeline_cnae_sections s ON CAST(substr(o.value, 1, 2) AS INTEGER) BETWEEN s.division_from AND s.division_to
WHERE {condition}
GROUP BY c.formatted_number, o.value, {owner}, s.section, s.name
"""
_DECLARED_SQL = _INSERT.format(origin="'declarado_no_edital'", owner="''", condition="o.kind = 'setor_declarado'")
_OWNED_SQL = _INSERT.format(origin="'dono_provado'", owner="o.subject_party", condition="o.kind = 'cnae' AND o.subject_party IS NOT NULL")


def load_sector(source: sqlite3.Connection) -> None:
    source.execute(_DECLARED_SQL)
    source.execute(_OWNED_SQL)
