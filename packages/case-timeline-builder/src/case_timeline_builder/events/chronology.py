"""The chronology of one case: every event, oldest first, with the changes of state derived from them."""

from dataclasses import replace

from cade_case_store.models import StoredCase
from case_timeline_builder.events.state_changes import derive_state_changes
from case_timeline_builder.events.text_events import events_from_texts
from case_timeline_builder.events.timeline_event import TimelineEvent
from case_timeline_builder.events.title_events import events_from_records
from case_timeline_builder.extraction.case_documents import CaseDocument


def build_chronology(case: StoredCase, documents: tuple[CaseDocument, ...], profile: str, cancellations: dict[str, tuple[str, str]]) -> tuple[TimelineEvent, ...]:
    """Events from titles, movements, the cadastral type and the read texts; cancelled documents keep their events, marked (P-10)."""
    observed = tuple(_invalidate_if_cancelled(e, cancellations) for e in (*events_from_records(case), *events_from_texts(documents, profile)))
    return tuple(sorted((*observed, *derive_state_changes(observed)), key=lambda e: e.sort_key))


def _invalidate_if_cancelled(event: TimelineEvent, cancellations: dict[str, tuple[str, str]]) -> TimelineEvent:
    cancelled = cancellations.get(event.source_document_id) if event.source_document_id else None
    return replace(event, invalidated_by=cancelled[0], invalidated_at=cancelled[1]) if cancelled else event
