"""``processo`` and ``caso``. The case ficha is the aggregate of the fichas of its documents, so it is loaded last."""

import sqlite3

from case_consolidation.case_grouping import CaseGrouping, ProcessLink, principal_processes
from case_consolidation.evidence_vocabulary import SG_INSTRUCTION_CLOSED

_PROCESSES_SQL = """
SELECT c.normalized_number, c.formatted_number, COALESCE(s.case_class, '') AS case_class, COALESCE(c.sei_type_label, '') AS registered_type,
       COALESCE(s.opened_on, '') AS opened_on, COALESCE(s.closed_on, '') AS closed_on, COALESCE(s.operation_nature, '') AS operation_nature, c.public_url
FROM cases c JOIN case_timeline_case_summary s USING (case_id)
ORDER BY c.formatted_number
"""
_LINKS_SQL = """
SELECT c.normalized_number AS host, r.related_normalized_number AS member, r.relation_type AS relation
FROM related_cases r JOIN cases c USING (case_id)
"""
# The SG closed its instruction (a PA's "Despacho SG Encerramento"): the phase ended, the case went on to the Tribunal.
_SG_INSTRUCTION_CLOSED = (f"EXISTS (SELECT 1 FROM consolidado.caso_evento e WHERE e.id_case = pr.id_case AND e.tipo = '{SG_INSTRUCTION_CLOSED}'"
                          " AND e.invalidado_por = '')")
_LAST_MOVEMENT = ("FROM consolidado.processo_andamento a JOIN consolidado.processo p ON p.id_sei_process = a.id_sei_process"
                  " WHERE p.id_case = pr.id_case ORDER BY a.ocorrido_em DESC, a.ordem DESC LIMIT 1")
_CASES_SQL = f"""
INSERT INTO consolidado.caso (id_case, grouping_rule, id_sei_process_principal, case_class, rito, complexidade, phase, situacao, situacao_basis, opened_on, closed_on,
                              closing_basis, dias_ate_encerramento, natureza_operacao, document_count, ultimo_andamento_em, ultimo_andamento_unidade)
SELECT pr.id_case, ?, pr.id_sei_process, pr.case_class, COALESCE(s.rite, ''), CASE WHEN s.complexo = 1 THEN 'sim' ELSE '' END, COALESCE(s.phase, ''),
       CASE WHEN pr.closed_on <> '' THEN 'encerrado' WHEN s.phase = 'aberta' OR {_SG_INSTRUCTION_CLOSED} THEN 'em_tramitacao' ELSE '' END,
       CASE WHEN pr.closed_on <> '' THEN COALESCE(s.closing_basis, '') WHEN s.phase = 'aberta' THEN 'fase_aberta'
            WHEN {_SG_INSTRUCTION_CLOSED} THEN '{SG_INSTRUCTION_CLOSED}' ELSE 'sem_prova' END,
       pr.opened_on, pr.closed_on, COALESCE(s.closing_basis, ''), CASE WHEN pr.closed_on <> '' THEN s.days_to_closing END, pr.natureza_operacao,
       (SELECT COUNT(*) FROM consolidado.ficha_documento f WHERE f.id_case = pr.id_case),
       COALESCE((SELECT a.ocorrido_em {_LAST_MOVEMENT}), ''), COALESCE((SELECT a.unidade {_LAST_MOVEMENT}), '')
FROM consolidado.processo pr
JOIN cases c ON c.formatted_number = pr.id_sei_process
JOIN case_timeline_case_summary s ON s.case_id = c.case_id
WHERE pr.is_principal = 1
"""


def load_processes(source: sqlite3.Connection, grouping: CaseGrouping) -> dict[str, str]:
    """One row per built process; returns the case of each process (by formatted number). The grouping rule decides the case and its principal process."""
    processes = source.execute(_PROCESSES_SQL).fetchall()
    links = tuple(ProcessLink(row["host"], row["member"], row["relation"]) for row in source.execute(_LINKS_SQL))
    case_of_number = grouping.case_of_processes(tuple(row["normalized_number"] for row in processes), links)
    principals = principal_processes(case_of_number)
    rows = [(row["formatted_number"], case_of_number[row["normalized_number"]], int(row["normalized_number"] in principals), row["case_class"], row["registered_type"],
             row["opened_on"], row["closed_on"], row["operation_nature"], row["public_url"]) for row in processes]
    source.executemany("INSERT INTO consolidado.processo (id_sei_process, id_case, is_principal, case_class, registered_type, opened_on, closed_on, natureza_operacao, url)"
                       " VALUES (?,?,?,?,?,?,?,?,?)", rows)
    return {row["formatted_number"]: case_of_number[row["normalized_number"]] for row in processes}


def load_cases(source: sqlite3.Connection, grouping_rule: str) -> None:
    source.execute(_CASES_SQL, (grouping_rule,))
