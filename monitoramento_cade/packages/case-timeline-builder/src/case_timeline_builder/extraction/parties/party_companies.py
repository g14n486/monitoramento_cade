"""Which company a party is, by the root of its CNPJ (the first eight digits: head office and branches share it).

Only a CNPJ that was attributed to a party counts, and a party whose attributed CNPJs have different roots stays
without one: guessing would merge two companies. An economic group is another thing and rules cannot tell it.
"""

from collections.abc import Iterable

from case_timeline_builder.extraction.values.observations import Observation


def cnpj_root(cnpj: str) -> str:
    return "".join(ch for ch in cnpj if ch.isdigit())[:8]


def company_roots(observations: Iterable[Observation]) -> dict[str, str]:
    roots_by_party: dict[str, set[str]] = {}
    for observation in observations:
        if observation.kind == "cnpj" and observation.subject:
            roots_by_party.setdefault(observation.subject, set()).add(cnpj_root(observation.value))
    return {party: next(iter(roots)) for party, roots in roots_by_party.items() if len(roots) == 1}
