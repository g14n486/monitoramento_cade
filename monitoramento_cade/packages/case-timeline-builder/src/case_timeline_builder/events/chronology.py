"""The chronology of one case: every event, oldest first, with the changes of state derived from them."""

from dataclasses import replace

from cade_case_store.models import StoredCase
from case_timeline_builder.domain.event_vocabulary import JUDGED_BY_TITLE, PLENARY_DECISION, SESSION_WITHOUT_DECISION
from case_timeline_builder.events.state_changes import derive_state_changes
from case_timeline_builder.events.text_events import events_from_texts
from case_timeline_builder.events.timeline_event import TimelineEvent
from case_timeline_builder.events.title_events import events_from_records
from case_timeline_builder.extraction.case_documents import CaseDocument


def build_chronology(case: StoredCase, documents: tuple[CaseDocument, ...], profile: str, cancellations: dict[str, tuple[str, str]]) -> tuple[TimelineEvent, ...]:
    """Events from titles, movements, the cadastral type and the read texts; cancelled documents keep their events, marked (P-10)."""
    observed = tuple(_invalidate_if_cancelled(e, cancellations) for e in (*events_from_records(case), *events_from_texts(documents, profile)))
    observed = _undo_judgment_of_sessions_without_decision(observed)
    return tuple(sorted((*observed, *derive_state_changes(observed)), key=lambda e: e.sort_key))


def _invalidate_if_cancelled(event: TimelineEvent, cancellations: dict[str, tuple[str, str]]) -> TimelineEvent:
    cancelled = cancellations.get(event.source_document_id) if event.source_document_id else None
    return replace(event, invalidated_by=cancelled[0], invalidated_at=cancelled[1]) if cancelled else event


def _undo_judgment_of_sessions_without_decision(events: tuple[TimelineEvent, ...]) -> tuple[TimelineEvent, ...]:
    """A certidão de julgamento is titled the same whether the Plenary decided or a councillor asked to review the case. When its
    text records the session without decision, the event its title gave is kept, marked invalid by the rule that read the text.
    A certificate that also has a decision decides: the final one often retells the earlier request to review before the decision."""
    decided = {e.source_document_id for e in events if e.event_type == PLENARY_DECISION}
    events = tuple(e for e in events if not (e.event_type == SESSION_WITHOUT_DECISION and e.source_document_id in decided))
    without_decision = {e.source_document_id: e for e in events if e.event_type == SESSION_WITHOUT_DECISION and e.source_document_id}
    return tuple(replace(e, invalidated_by=without_decision[e.source_document_id].trigger_id, invalidated_at=without_decision[e.source_document_id].occurred_on)
                 if e.event_type == JUDGED_BY_TITLE and not e.is_invalidated and e.source_document_id in without_decision else e
                 for e in events)
