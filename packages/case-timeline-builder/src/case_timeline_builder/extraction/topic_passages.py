"""Where a case's documents discuss an analytic topic (the relevant market, for one), page by page.

This only says where and how often a topic is written about, and in which kind of document and on which date: it
does not read an argument, an author or a stance. That is a reading, left to a person or to the assisted step.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from case_timeline_builder.extraction.term_pattern import term_pattern
from case_timeline_builder.domain.dictionaries import SearchTopic
from case_timeline_builder.extraction.case_documents import CaseDocument


@dataclass(frozen=True, slots=True)
class TopicPassage:
    subject: str
    document_ref: str
    page: int
    hits: int


def topic_passages(documents: Iterable[CaseDocument], topics: tuple[SearchTopic, ...]) -> tuple[TopicPassage, ...]:
    patterns = {topic.subject: (term_pattern(topic.terms), frozenset(topic.document_kinds)) for topic in topics}
    found = []
    for document in documents:
        for page_number, normalized in enumerate(document.normalized_pages, start=1):
            for subject, (pattern, kinds) in patterns.items():
                if kinds and document.kind not in kinds:
                    continue
                if hits := len(pattern.findall(normalized)):
                    found.append(TopicPassage(subject, document.source_ref, page_number, hits))
    return tuple(found)
