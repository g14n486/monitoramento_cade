"""Applies the text rules to the documents that were read: one event per rule and document, dated by the document."""

from case_timeline_builder.events.text_rule import TextEventRule
from case_timeline_builder.events.text_rules import TEXT_EVENT_RULES
from case_timeline_builder.events.timeline_event import DIRECT, FROM_DOCUMENT_TEXT, TimelineEvent
from case_timeline_builder.extraction.case_documents import CaseDocument
from case_timeline_builder.extraction.redaction import redact_email_users
from case_timeline_builder.extraction.text_blocks import context_around


def events_from_texts(documents: tuple[CaseDocument, ...], profile: str, rules: tuple[TextEventRule, ...] = TEXT_EVENT_RULES) -> tuple[TimelineEvent, ...]:
    """The first match of each rule of the case's profile, in each document of a kind the rule reads."""
    profile_rules = tuple(rule for rule in rules if rule.applies_to_profile(profile))
    events = []
    for document in documents:
        for rule in (r for r in profile_rules if document.kind in r.document_kinds):
            event = _first_event(document, rule)
            if event is not None:
                events.append(event)
    return tuple(events)


def _first_event(document: CaseDocument, rule: TextEventRule) -> TimelineEvent | None:
    for page_number, (page_text, normalized) in enumerate(zip(document.pages, document.normalized_pages, strict=True), start=1):
        match = rule.find(normalized)
        if match:
            return TimelineEvent(
                event_type=rule.event_type, occurred_on=document.date, date_basis="documento" if document.date else "incerta", attribute=rule.attribute,
                from_value=rule.from_value, to_value=rule.new_value(match), source_kind=FROM_DOCUMENT_TEXT, source_ref=document.source_ref,
                source_document_id=document.sei_document_id, source_title=document.title, page=page_number,
                excerpt=redact_email_users(context_around(page_text, match.start(), match.end())), trigger_id=f"text_rule.{rule.rule_id}",
                trigger_status=rule.status.value, evidence_strength=DIRECT)
    return None
