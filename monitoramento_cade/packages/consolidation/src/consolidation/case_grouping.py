"""Which processes are one case. The single place that decides it, so changing the rule changes nothing else.

The rule in use (decided by the project's owner on 14/12/2026, provisionally) joins a process to the one it was annexed to:
the SEI records "Processo X anexado" in the receiving process, and the collector keeps the annexation as it stands after the
last attach or detach (``related_cases.relation_type = 'annexed'``). The receiving process leads the case. Appendices, moved
documents and citations join nothing. Only processes in the base are joined: a link to a process never collected stays a link.

The rule's name is stored on every case, so a case made under a provisional rule can be recognized. The rules are pure: they
receive the process numbers and the links, and read nothing themselves.
"""

from collections.abc import Callable
from dataclasses import dataclass

ANNEXED = "annexed"


@dataclass(frozen=True, slots=True)
class ProcessLink:
    host: str  # normalized number of the process that holds the link (the receiving one, for an annexation)
    member: str  # normalized number of the linked process
    relation: str


@dataclass(frozen=True, slots=True)
class CaseGrouping:
    rule: str
    # (normalized numbers of the processes in the base, links between processes) -> id_case of each process
    case_of_processes: Callable[[tuple[str, ...], tuple[ProcessLink, ...]], dict[str, str]]


def _each_process_alone(numbers: tuple[str, ...], _links: tuple[ProcessLink, ...]) -> dict[str, str]:
    return {number: number for number in numbers}


def _by_annexation(numbers: tuple[str, ...], links: tuple[ProcessLink, ...]) -> dict[str, str]:
    in_base = set(numbers)
    received_by = {link.member: link.host for link in links if link.relation == ANNEXED and {link.host, link.member} <= in_base}
    return {number: _receiving_root(number, received_by) for number in numbers}


def _receiving_root(number: str, received_by: dict[str, str]) -> str:
    """Follows the annexations up to the process that received the others. A cycle (never seen) ends at its smallest number."""
    path: list[str] = [number]
    while (host := received_by.get(path[-1])) is not None:
        if host in path:
            return min(path[path.index(host):])
        path.append(host)
    return path[-1]


def principal_processes(case_of_process: dict[str, str]) -> set[str]:
    """The process that leads each case: the one whose number names the case, or else the first by number."""
    principals = {number for number, id_case in case_of_process.items() if number == id_case}
    led = {case_of_process[number] for number in principals}
    for number in sorted(case_of_process):
        if case_of_process[number] not in led:
            principals.add(number)
            led.add(case_of_process[number])
    return principals


ONE_PROCESS_PER_CASE = CaseGrouping("um_processo_por_caso_provisorio", _each_process_alone)
BY_ANNEXATION = CaseGrouping("anexacao_provisoria", _by_annexation)
