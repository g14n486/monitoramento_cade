"""Changes of state derived from the order of dated events: class (PP, IA, PA) and rite (sumário, ordinário).

A change is only derived between two values the documents prove; it points to the later document and says
``from`` (the earlier value) and ``to``. Nothing is invented when the earlier value is missing (P-30, P-31).
"""

from dataclasses import replace

from case_timeline_builder.domain.source_records import SourceKind
from case_timeline_builder.domain.trigger import TriggerStatus
from case_timeline_builder.events.timeline_event import TimelineEvent
from case_timeline_builder.domain.evidence_strength import INDICATION
from case_timeline_builder.domain.event_vocabulary import (ATTRIBUTE_CLASS, ATTRIBUTE_RITE, CLASS_CHANGED, CLASS_INSTALLED, RITE_ADOPTED,
                                                           RITE_CHANGED)


def derive_state_changes(events: tuple[TimelineEvent, ...]) -> tuple[TimelineEvent, ...]:
    valid = sorted((e for e in events if not e.is_invalidated), key=lambda e: e.sort_key)
    return (*_class_changes(valid), *_rite_changes(valid))


def _class_changes(events: list[TimelineEvent]) -> list[TimelineEvent]:
    changes, current = [], ""
    for event in (e for e in events if e.event_type == CLASS_INSTALLED):
        if current and event.to_value != current:
            changes.append(_derived(event, CLASS_CHANGED, ATTRIBUTE_CLASS, current, "derived.class_chain"))
        current = event.to_value
    return changes


def _rite_changes(events: list[TimelineEvent]) -> list[TimelineEvent]:
    changes, current = [], ""
    for event in (e for e in events if e.event_type in (RITE_ADOPTED, RITE_CHANGED)):
        if event.event_type == RITE_ADOPTED and current and event.to_value != current:
            changes.append(_derived(event, RITE_CHANGED, ATTRIBUTE_RITE, current, "derived.rite_chain"))
        current = event.to_value
    return changes


def _derived(later: TimelineEvent, event_type: str, attribute: str, from_value: str, trigger_id: str) -> TimelineEvent:
    status = TriggerStatus.OBSERVED if later.trigger_status == TriggerStatus.OBSERVED else TriggerStatus.HYPOTHESIS
    return replace(later, event_type=event_type, attribute=attribute, from_value=from_value, source_kind=SourceKind.DERIVED, trigger_id=trigger_id,
                   trigger_status=status.value, evidence_strength=INDICATION)
