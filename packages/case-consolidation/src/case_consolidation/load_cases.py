"""``processo`` and ``caso``. The case ficha is the aggregate of the fichas of its documents, so it is loaded last."""

import sqlite3
from collections.abc import Callable

_PROCESSES_SQL = """
SELECT c.normalized_number, c.formatted_number, COALESCE(s.case_class, '') AS case_class, COALESCE(c.sei_type_label, '') AS registered_type,
       COALESCE(s.opened_on, '') AS opened_on, COALESCE(s.closed_on, '') AS closed_on, COALESCE(s.operation_nature, '') AS operation_nature, c.public_url
FROM cases c JOIN case_timeline_case_summary s USING (case_id)
ORDER BY c.formatted_number
"""
_CASES_SQL = """
INSERT INTO consolidado.caso (id_case, grouping_rule, id_sei_process_principal, case_class, rito, complexidade, phase, situacao, situacao_basis, opened_on, closed_on,
                              closing_basis, natureza_operacao, document_count)
SELECT pr.id_case, ?, pr.id_sei_process, pr.case_class, COALESCE(s.rite, ''), CASE WHEN s.complexo = 1 THEN 'sim' ELSE '' END, COALESCE(s.phase, ''),
       CASE WHEN pr.closed_on <> '' THEN 'encerrado' WHEN s.phase = 'aberta' THEN 'em_tramitacao' ELSE '' END,
       CASE WHEN pr.closed_on <> '' THEN COALESCE(s.closing_basis, '') WHEN s.phase = 'aberta' THEN 'fase_aberta' ELSE 'sem_prova' END,
       pr.opened_on, pr.closed_on, COALESCE(s.closing_basis, ''), pr.natureza_operacao,
       (SELECT COUNT(*) FROM consolidado.ficha_documento f WHERE f.id_case = pr.id_case)
FROM consolidado.processo pr
JOIN cases c ON c.formatted_number = pr.id_sei_process
JOIN case_timeline_case_summary s ON s.case_id = c.case_id
WHERE pr.is_principal = 1
"""


def load_processes(source: sqlite3.Connection, case_of: Callable[[str], str]) -> dict[str, str]:
    """One row per built process; returns the case of each process. The first process of a case (by number) is its principal one."""
    case_of_process: dict[str, str] = {}
    principals: set[str] = set()
    rows = []
    for row in source.execute(_PROCESSES_SQL).fetchall():
        id_case = case_of(row["normalized_number"])
        rows.append((row["formatted_number"], id_case, int(id_case not in principals), row["case_class"], row["registered_type"], row["opened_on"], row["closed_on"],
                     row["operation_nature"], row["public_url"]))
        principals.add(id_case)
        case_of_process[row["formatted_number"]] = id_case
    source.executemany("INSERT INTO consolidado.processo (id_sei_process, id_case, is_principal, case_class, registered_type, opened_on, closed_on, natureza_operacao, url)"
                       " VALUES (?,?,?,?,?,?,?,?,?)", rows)
    return case_of_process


def load_cases(source: sqlite3.Connection, grouping_rule: str) -> None:
    source.execute(_CASES_SQL, (grouping_rule,))
