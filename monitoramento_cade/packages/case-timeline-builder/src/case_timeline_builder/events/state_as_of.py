"""What was true of a case on a given day, read from its chronology (rows of the events table).

The strongest evidence that is not later than the day wins: the SG's adoption or an explicit conversion over the
party's request, and any of them over the cadastral type, which is dated at collection and says nothing about
earlier days. Each answer names the event and the document it comes from.
"""

from collections.abc import Mapping, Sequence

from case_timeline_builder.domain.event_vocabulary import (ATTRIBUTE_CLASS, ATTRIBUTE_COMPLEXITY, ATTRIBUTE_RITE, CLASS_EVIDENCE, COMPLEXITY_EVIDENCE,
                                                           PHASE_CLOSING, PHASE_OPENING, RITE_EVIDENCE)



def state_as_of(events: Sequence[Mapping[str, object]], as_of: str) -> dict[str, object]:
    usable = sorted((e for e in events if not e["invalidated_by"] and str(e["occurred_on"])[:10] and str(e["occurred_on"])[:10] <= as_of),
                    key=lambda e: (str(e["occurred_on"]), str(e["sei_document_id"])))
    return {
        "classe": _strongest(usable, ATTRIBUTE_CLASS, CLASS_EVIDENCE),
        "rito": _strongest(usable, ATTRIBUTE_RITE, RITE_EVIDENCE),
        "complexidade": _strongest(usable, ATTRIBUTE_COMPLEXITY, COMPLEXITY_EVIDENCE),
        "fase": _phase(usable),
        "ultimo_ato": _describe(usable[-1]) if usable else None,
    }


def _phase(events: Sequence[Mapping[str, object]]) -> dict[str, object] | None:
    """``encerrada`` after an archiving or closing, until a later instauração opens another phase; ``aberta`` once any phase was opened."""
    marks = [e for e in events if e["event_type"] in (*PHASE_OPENING, *PHASE_CLOSING)]
    if not marks:
        return None
    last = marks[-1]
    return {**_describe(last), "valor": "encerrada" if last["event_type"] in PHASE_CLOSING else "aberta"}


def _strongest(events: Sequence[Mapping[str, object]], attribute: str, evidence_tiers: tuple[tuple[str, ...], ...]) -> dict[str, object] | None:
    """The latest event of the strongest tier that has any."""
    return next((found for tier in evidence_tiers if (found := _latest(events, attribute, tier))), None)


def _latest(events: Sequence[Mapping[str, object]], attribute: str, types: tuple[str, ...]) -> dict[str, object] | None:
    matching = [e for e in events if e["attribute"] == attribute and e["event_type"] in types]
    return _describe(matching[-1]) if matching else None


def _describe(event: Mapping[str, object]) -> dict[str, object]:
    return {"valor": event["to_value"], "desde": event["occurred_on"], "pelo_evento": event["event_type"], "base_da_data": event["date_basis"],
            "sei_document_id": event["sei_document_id"], "documento": event["document_title"]}
