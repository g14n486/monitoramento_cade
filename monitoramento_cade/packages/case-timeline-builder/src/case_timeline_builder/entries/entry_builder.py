"""Builds the rows of the timeline of one case: filled from metadata, or waiting for a specific document."""

from dataclasses import dataclass

from cade_case_store.models import StoredCase
from text_tools.text_matching import normalize_for_matching
from case_timeline_builder.domain.case_profiles import profile_for_class
from case_timeline_builder.entries.entry_invalidation import invalidate_cancelled_documents
from case_timeline_builder.domain.source_records import SourceKind, SourceRecord, collect_source_records
from case_timeline_builder.domain.timeline_entry import FILLED, TO_FILL, TimelineEntry
from case_timeline_builder.domain.trigger import Trigger, TriggerMatch
from case_timeline_builder.triggers import ALL_TRIGGERS
from case_timeline_builder.domain.variables import VARIABLES_BY_KEY, variables_read_from

BUILDER_NAME = "case-timeline-builder"
CLASS_VARIABLE = "classe_processual"


@dataclass(frozen=True, slots=True)
class BuiltTimeline:
    profile: str
    entries: tuple[TimelineEntry, ...]
    unrecognized_records: tuple[SourceRecord, ...]


def build_timeline_entries(case: StoredCase, triggers: tuple[Trigger, ...] = ALL_TRIGGERS) -> BuiltTimeline:
    entries: list[TimelineEntry] = []
    unrecognized: list[SourceRecord] = []
    for record in collect_source_records(case):
        matches = firing_triggers(record, triggers)
        if not matches:
            unrecognized.append(record)
        for trigger, match in matches:
            entries.extend(_entries_for(record, trigger, match))
    profile = _profile_of(entries)
    applicable = tuple(e for e in entries if profile in VARIABLES_BY_KEY[e.variable].applies_to)
    ordered = sorted(invalidate_cancelled_documents(applicable, case), key=lambda e: (e.variable, e.effective_date, e.source_ref))
    return BuiltTimeline(profile, tuple(ordered), tuple(unrecognized))


# Each tuple of triggers grouped by source once, held with the tuple itself so its id cannot be reused by another.
# A @cache keyed by the tuple would hash every trigger on every record: that cost more than the matching.
_TRIGGERS_BY_SOURCE: dict[int, tuple[tuple[Trigger, ...], dict[SourceKind, tuple[Trigger, ...]]]] = {}


def _triggers_reading(triggers: tuple[Trigger, ...], source: SourceKind) -> tuple[Trigger, ...]:
    """Only the triggers of one source are tried on a record (checked first, it is the cheapest filter)."""
    held = _TRIGGERS_BY_SOURCE.get(id(triggers))
    if held is None or held[0] is not triggers:
        grouped: dict[SourceKind, list[Trigger]] = {}
        for trigger in triggers:
            grouped.setdefault(trigger.source, []).append(trigger)
        held = (triggers, {kind: tuple(members) for kind, members in grouped.items()})
        _TRIGGERS_BY_SOURCE[id(triggers)] = held
    return held[1].get(source, ())


def firing_triggers(record: SourceRecord, triggers: tuple[Trigger, ...]) -> list[tuple[Trigger, TriggerMatch]]:
    """Triggers of the record's source that match, minus those another matching trigger declares it supersedes."""
    normalized = normalize_for_matching(record.text)
    matching = [(t, m) for t in _triggers_reading(triggers, record.kind) if (m := t.match(record.text, normalized))]
    superseded = {trigger_id for t, _ in matching for trigger_id in t.supersedes}
    return [(t, m) for t, m in matching if t.trigger_id not in superseded]


def _entries_for(record: SourceRecord, trigger: Trigger, match: TriggerMatch) -> list[TimelineEntry]:
    effective_date, date_basis = effective_date_of(record)
    document_id = match.captures.get("document_id", record.document_id)

    def entry(variable: str, status: str, value: dict[str, str] | None) -> TimelineEntry:
        return TimelineEntry(
            variable=variable, status=status, value=value, effective_date=effective_date, date_basis=date_basis,
            source_kind=record.kind.value, source_ref=record.ref, source_document_id=document_id, source_title=record.text,
            document_kind=trigger.document_kind, trigger_id=trigger.trigger_id, trigger_status=trigger.status.value,
            matched_text=match.matched_text, filled_by=BUILDER_NAME if status == FILLED else "",
        )

    filled = [entry(f.variable, FILLED, f.build_value(match, record.unit)) for f in trigger.fills]
    to_fill = [entry(v.key, TO_FILL, None) for v in variables_read_from(trigger.document_kind)] if trigger.document_kind else []
    return filled + to_fill


def effective_date_of(record: SourceRecord) -> tuple[str, str]:
    if record.kind is SourceKind.CASE_TYPE:
        return record.collected_on, "coleta"
    if record.kind is SourceKind.MOVEMENT:
        return record.occurred_at, "andamento"
    if record.document_date:
        return record.document_date, "documento"
    return (record.registration_date, "juntada") if record.registration_date else ("", "incerta")


def _profile_of(entries: list[TimelineEntry]) -> str:
    classes = [e.value["classe"] for e in entries if e.variable == CLASS_VARIABLE and e.value]
    return profile_for_class(classes[0] if classes else "")
