"""Applies the text rules to the documents that were read: one event per rule and document, dated by the document.

Documents are read oldest first, so each one knows the rite its predecessors decided (``RITE_STAGES``): a rule limited
to some stages (a conversion to ordinary, in a case not yet ordinary) reads only while the case is in one of them.
"""

from case_timeline_builder.events.text_rule import TextEventRule
from case_timeline_builder.domain.event_vocabulary import RITE_DECIDED, RITE_NOT_PROVEN
from case_timeline_builder.events.text_rules import TEXT_EVENT_RULES
from case_timeline_builder.domain.source_records import SourceKind
from case_timeline_builder.events.timeline_event import TimelineEvent
from case_timeline_builder.domain.evidence_strength import DIRECT
from case_timeline_builder.extraction.case_documents import CaseDocument
from case_timeline_builder.extraction.redaction import redact_email_users
from case_timeline_builder.extraction.text_blocks import context_around


def events_from_texts(documents: tuple[CaseDocument, ...], profile: str, rules: tuple[TextEventRule, ...] = TEXT_EVENT_RULES) -> tuple[TimelineEvent, ...]:
    """The first match of each rule of the case's profile, in each document of a kind the rule reads and a rite stage it reads in."""
    profile_rules = tuple(rule for rule in rules if rule.applies_to_profile(profile))
    events: list[TimelineEvent] = []
    for document in sorted(documents, key=_oldest_first):
        stage = rite_stage_before(events, document.date)
        for rule in (r for r in profile_rules if document.kind in r.document_kinds and r.reads_in_rite(stage)):
            event = _first_event(document, rule)
            if event is not None:
                events.append(event)
    return tuple(events)


def rite_stage_before(events: list[TimelineEvent], day: str) -> str:
    """The rite the documents dated before ``day`` decided (the latest adoption or conversion); undated, nothing is proved before it."""
    decided = [e for e in events if e.event_type in RITE_DECIDED and not e.is_invalidated and e.occurred_on and day and e.occurred_on[:10] < day[:10]]
    return max(decided, key=lambda e: e.sort_key).to_value if decided else RITE_NOT_PROVEN


def _oldest_first(document: CaseDocument) -> tuple[str, str]:
    return (document.date[:10] or "9999-99-99", document.sei_document_id.zfill(12))


def _first_event(document: CaseDocument, rule: TextEventRule) -> TimelineEvent | None:
    for page_number, (page_text, normalized) in enumerate(zip(document.pages, document.normalized_pages, strict=True), start=1):
        match = rule.find(normalized)
        if match:
            return TimelineEvent(
                event_type=rule.event_type, occurred_on=document.date, date_basis="documento" if document.date else "incerta", attribute=rule.attribute,
                from_value=rule.from_value, to_value=rule.new_value(match), source_kind=SourceKind.DOCUMENT_TEXT, source_ref=document.source_ref,
                source_document_id=document.sei_document_id, source_title=document.title, page=page_number,
                excerpt=redact_email_users(context_around(page_text, match.start(), match.end())), trigger_id=f"text_rule.{rule.rule_id}",
                trigger_status=rule.status.value, evidence_strength=DIRECT)
    return None
