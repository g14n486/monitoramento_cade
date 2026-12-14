"""Events announced by the triggers (a title, a movement or the cadastral type): read from the cheap records, no text needed."""

from cade_case_store.models import StoredCase
from case_timeline_builder.events.timeline_event import TimelineEvent
from case_timeline_builder.domain.evidence_strength import DIRECT, INDICATION
from case_timeline_builder.entries.entry_builder import effective_date_of, firing_triggers
from case_timeline_builder.domain.source_records import SourceKind, collect_source_records
from case_timeline_builder.domain.trigger import Trigger
from case_timeline_builder.triggers import ALL_TRIGGERS

def events_from_records(case: StoredCase, triggers: tuple[Trigger, ...] = ALL_TRIGGERS) -> tuple[TimelineEvent, ...]:
    events = []
    for record in collect_source_records(case):
        occurred_on, date_basis = effective_date_of(record)
        for trigger, match in firing_triggers(record, triggers):
            for declared in trigger.events:
                events.append(TimelineEvent(
                    event_type=declared.event_type, occurred_on=occurred_on, date_basis=date_basis, attribute=declared.attribute,
                    from_value=declared.from_value, to_value=declared.new_value(match), source_kind=record.kind,
                    source_ref="" if record.kind is SourceKind.CASE_TYPE else record.ref, source_document_id=record.document_id,
                    source_title=record.text, page=0, excerpt=match.matched_text, trigger_id=trigger.trigger_id,
                    trigger_status=trigger.status.value, evidence_strength=INDICATION if record.kind is SourceKind.CASE_TYPE else DIRECT))
    return tuple(events)
