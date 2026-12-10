"""Mentions: every place where a word of a search topic appears, with its context, to be checked by a person.

A mention proves nothing. It is the lenient layer next to the strict rules: it lists what the dictionaries
(``dict/termos_*.csv``) point at, says where it is (document, page, date, kind) and whether a strict text rule
already turns that very passage into an event (``covered_by``). Passages not covered are the candidates for
a new rule, or for the conclusion that the phrase is noise.
"""

import re
from dataclasses import dataclass

from case_timeline_builder.domain.dictionaries import SearchTopic
from case_timeline_builder.events.text_rule import TextEventRule
from case_timeline_builder.events.text_rules import TEXT_EVENT_RULES
from case_timeline_builder.extraction.case_documents import CaseDocument
from case_timeline_builder.extraction.redaction import redact_email_users
from case_timeline_builder.extraction.term_pattern import term_pattern


@dataclass(frozen=True, slots=True)
class Mention:
    subject: str
    term: str
    sei_document_id: str
    document_kind: str
    title: str
    date: str
    page: int
    pages: int
    before: str
    matched: str
    after: str
    covered_by: str


def find_mentions(documents: tuple[CaseDocument, ...], topics: tuple[SearchTopic, ...], context_chars: int = 160,
                  rules: tuple[TextEventRule, ...] = TEXT_EVENT_RULES) -> tuple[Mention, ...]:
    """Mentions of every topic in the documents that have text (and, when the topic limits kinds, only in those kinds)."""
    patterns = {topic.subject: term_pattern(topic.terms) for topic in topics}
    kinds = {topic.subject: frozenset(topic.document_kinds) for topic in topics}
    mentions = []
    for document in documents:
        for page_number, (page_text, normalized) in enumerate(zip(document.pages, document.normalized_pages, strict=True), start=1):
            covered = _covered_spans(document, normalized, rules)
            for subject, pattern in patterns.items():
                if kinds[subject] and document.kind not in kinds[subject]:
                    continue
                mentions += [_mention(document, subject, match, page_text, page_number, context_chars, covered) for match in pattern.finditer(normalized)]
    return tuple(mentions)


def _covered_spans(document: CaseDocument, normalized_page: str, rules: tuple[TextEventRule, ...]) -> list[tuple[int, int, str]]:
    spans = []
    for rule in rules:
        if document.kind in rule.document_kinds:
            spans += [(m.start(), m.end(), rule.rule_id) for m in rule.pattern.finditer(normalized_page)]
    return spans


def _mention(document: CaseDocument, subject: str, match: re.Match[str], page_text: str, page_number: int, context_chars: int,
             covered: list[tuple[int, int, str]]) -> Mention:
    start, end = match.span()
    rule_ids = sorted({rule_id for begin, finish, rule_id in covered if begin < end and start < finish})
    return Mention(
        subject=subject, term=" ".join(match.group(0).split()), sei_document_id=document.sei_document_id, document_kind=document.kind,
        title=document.title, date=document.date, page=page_number, pages=len(document.pages),
        before=_clean(page_text[max(0, start - context_chars):start]), matched=_clean(page_text[start:end]),
        after=_clean(page_text[end:end + context_chars]), covered_by="|".join(rule_ids))


def _clean(text: str) -> str:
    return redact_email_users(" ".join(text.split()))
