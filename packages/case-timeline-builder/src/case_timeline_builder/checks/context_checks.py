"""Checks of what was extracted against the passage it was read from: the first, automatic, reading of the context.

A check never changes or removes a value. It adds a note beside it: ``apoia`` (the passage has a sign that the
value is about this case) or ``alerta`` (a sign that it may not be). No check is not "confirmed": only a model
answer or a person confirms, in the next stage. Each check exists because of a real case where it mattered.
"""

import re
from dataclasses import dataclass

from cade_case_store.identifiers import normalize_process_number
from case_timeline_builder.domain.source_records import SourceKind
from case_timeline_builder.events.timeline_event import TimelineEvent
from case_timeline_builder.extraction.parties.parties import party_key
from case_timeline_builder.extraction.values.extractors import EXTRACTORS
from case_timeline_builder.extraction.values.observations import Observation

SUPPORTS, ALERT = "apoia", "alerta"
ITEM_EVENT, ITEM_OBSERVATION = "evento", "observacao"
PROCESS_IN_EXCERPT = "contexto.processo_no_trecho"
OTHER_COMPANY_IN_EXCERPT = "contexto.outra_empresa_no_trecho"

_PROCESS_NUMBER = next(e for e in EXTRACTORS if e.kind == "processo_citado")
_NAME_WORD = r"[A-ZÀ-Ý][\w&\-.]*"
_CONNECTOR = r"(?:de|da|do|dos|das|e)"
_COMPANY = re.compile(rf"\b{_NAME_WORD}(?:\s+(?:{_CONNECTOR}\s+)?{_NAME_WORD}){{0,5}}?(?:\s+{_CONNECTOR})?\s+(?:Ltda\b\.?|LTDA\b\.?|S\.\s?A\b\.?|S/A\b|Eireli\b|EIRELI\b)")


@dataclass(frozen=True, slots=True)
class ContextCheck:
    item_kind: str
    item_key: str
    document_ref: str
    page: int
    check_id: str
    result: str
    detail: str


def check_context(case_number: str, events: tuple[TimelineEvent, ...], observations: tuple[Observation, ...]) -> tuple[ContextCheck, ...]:
    own = normalize_process_number(case_number)
    found = [check for event in events if _is_read_from_text(event) and (check := _process_in_excerpt(event, own))]
    found += [check for observation in observations if _is_owned_cnae(observation) and (check := _other_company_in_excerpt(observation))]
    return tuple(found)


def _is_read_from_text(event: TimelineEvent) -> bool:
    """The same events as ``v_case_timeline_checkable_items``: read from a text, of a document not cancelled."""
    return event.source_kind == SourceKind.DOCUMENT_TEXT and not event.is_invalidated


def _is_owned_cnae(observation: Observation) -> bool:
    """The same items as ``v_case_timeline_checkable_items``: a CNPJ or a cited document sits beside other names by nature."""
    return observation.kind == "cnae" and bool(observation.subject)


def _process_in_excerpt(event: TimelineEvent, own_number: str) -> ContextCheck | None:
    """A rule matched a sentence; the process it names says whether the sentence is about this case (a precedent's ementa, another case's certificate)."""
    named = list(dict.fromkeys(value for match in _PROCESS_NUMBER.pattern.finditer(event.excerpt) if (value := _PROCESS_NUMBER.normalize(match))))
    if not named:
        return None
    if own_number in {normalize_process_number(number) for number in named}:
        return _event_check(event, SUPPORTS, "o trecho cita este processo")
    return _event_check(event, ALERT, f"o trecho cita {', '.join(named)} e não este processo")


def _other_company_in_excerpt(observation: Observation) -> ContextCheck | None:
    """A CNAE owned by the party named in the same line or paragraph: a group's table names several companies, and the text alone does not say whose row it is."""
    owner = party_key(observation.subject)
    others = list(dict.fromkeys(name for match in _COMPANY.finditer(observation.context) if party_key(name := match[0].strip()) != owner))
    if not others:
        return None
    return ContextCheck(ITEM_OBSERVATION, observation.item_key, observation.source_ref, observation.page, OTHER_COMPANY_IN_EXCERPT, ALERT,
                        f"o trecho também nomeia: {', '.join(others)}")


def _event_check(event: TimelineEvent, result: str, detail: str) -> ContextCheck:
    return ContextCheck(ITEM_EVENT, event.item_key, event.source_ref, event.page, PROCESS_IN_EXCERPT, result, detail)
