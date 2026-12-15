"""Which other processes a case's documents cite. A citation is a number written in a document, not a precedent:
saying that a decision is a precedent, and for what, takes reading, which a rule cannot do.
"""

import collections
from collections.abc import Iterable
from dataclasses import dataclass

from cade_case_store.identifiers import normalize_process_number
from case_timeline_builder.extraction.values.observations import Observation

RELATED, CITED = "relacionado", "citado"
CITATION_KINDS = (RELATED, CITED)


@dataclass(frozen=True, slots=True)
class CaseCitation:
    cited_process: str
    document_ref: str
    kind: str  # ``relacionado`` when the portal itself lists the process as related to this case, otherwise ``citado``
    first_page: int
    mentions: int  # observations: one per process number and page, as they are stored


def case_citations(own_number: str, related_normalized_numbers: Iterable[str], observations: Iterable[Observation]) -> tuple[CaseCitation, ...]:
    related = set(related_normalized_numbers)
    pages: dict[tuple[str, str], list[int]] = collections.defaultdict(list)
    for observation in observations:
        if observation.kind == "processo_citado" and observation.value != own_number:
            pages[(observation.value, observation.source_ref)].append(observation.page)
    return tuple(CaseCitation(cited, ref, RELATED if normalize_process_number(cited) in related else CITED, min(found), len(found))
                 for (cited, ref), found in sorted(pages.items()))
