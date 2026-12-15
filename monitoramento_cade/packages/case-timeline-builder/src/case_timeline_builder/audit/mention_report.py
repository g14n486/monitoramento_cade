"""The audit view of a case: where the search-topic words appear, with context, and which passages no strict rule reads yet."""

import collections
from dataclasses import dataclass

from case_timeline_builder.domain.dictionaries import Dictionaries
from cade_case_store.models import StoredCase
from case_timeline_builder.extraction.case_documents import CaseDocument, TextReader, classify_documents, read_documents
from case_timeline_builder.audit.mentions import Mention, find_mentions


@dataclass(frozen=True, slots=True)
class MentionFilter:
    subjects: tuple[str, ...] = ()
    document_kind: str = ""
    sei_document_id: str = ""
    uncovered_only: bool = False
    context_chars: int = 160


def mentions_of_case(case: StoredCase, dictionaries: Dictionaries, read_text: TextReader, selection: MentionFilter = MentionFilter()) -> tuple[Mention, ...]:
    """Mentions in every downloaded document of the case (every kind: the point is to see what the strict rules miss)."""
    topics = _selected_topics(dictionaries, selection.subjects)
    all_kinds = frozenset(document.kind for document in classify_documents(case))
    documents = tuple(d for d in read_documents(case, all_kinds, read_text) if _is_selected(d, selection))
    found = find_mentions(documents, topics, selection.context_chars)
    return tuple(m for m in found if not selection.uncovered_only or not m.covered_by)


def summarize(mentions: tuple[Mention, ...]) -> list[dict[str, object]]:
    """Per subject and document kind: how many mentions, how many a strict rule already covers, in how many documents."""
    groups: dict[tuple[str, str], list[Mention]] = collections.defaultdict(list)
    for mention in mentions:
        groups[(mention.subject, mention.document_kind or "(sem tipo)")].append(mention)
    return [{"assunto": subject, "tipo_de_documento": kind, "mencoes": len(items), "cobertas_por_regra": sum(bool(m.covered_by) for m in items),
             "sem_regra": sum(not m.covered_by for m in items), "documentos": len({m.sei_document_id for m in items})}
            for (subject, kind), items in sorted(groups.items())]


def _selected_topics(dictionaries: Dictionaries, subjects: tuple[str, ...]):
    known = {topic.subject for topic in dictionaries.topics}
    unknown = [subject for subject in subjects if subject not in known]
    if unknown:
        raise ValueError(f"Assunto desconhecido: {', '.join(unknown)}. Os assuntos dos dicionários são: {', '.join(sorted(known)) or '(nenhum)'}.")
    return tuple(t for t in dictionaries.topics if not subjects or t.subject in subjects)


def _is_selected(document: CaseDocument, selection: MentionFilter) -> bool:
    return ((not selection.document_kind or document.kind == selection.document_kind)
            and (not selection.sei_document_id or document.sei_document_id == selection.sei_document_id))
