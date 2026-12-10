"""Which processes are one case. The single place that decides it, so changing the rule changes nothing else.

Today every process is its own case: the 15 links the portal gives between processes point to processes that were not
collected, and which kind of link joins processes (a restricted appendix? a moved document?) is a decision of the project's
owner, not of the code. The rule's name is stored on every case, so a case made under a provisional rule can be recognized.
"""

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CaseGrouping:
    rule: str
    case_of: Callable[[str], str]  # normalized process number -> id_case


ONE_PROCESS_PER_CASE = CaseGrouping("um_processo_por_caso_provisorio", lambda normalized_number: normalized_number)
