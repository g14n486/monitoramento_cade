"""The documents of a case that are worth reading: their kind, their text, ready to be searched."""

from collections.abc import Callable
from dataclasses import dataclass

from cade_core.models import StoredCase, StoredProtocol
from cade_core.text_matching import normalize_for_matching
from .document_text import OK, DocumentText
from .entry_builder import firing_triggers
from .source_records import SourceKind, SourceRecord
from .triggers import ALL_TRIGGERS

TextReader = Callable[[StoredProtocol], DocumentText]


@dataclass(frozen=True, slots=True)
class CaseDocument:
    """A protocol with the kind its title trigger gave it and, when read, its text and why it was not read."""

    source_ref: str
    sei_document_id: str
    title: str
    kind: str
    date: str
    text: DocumentText | None = None
    normalized: tuple[str, ...] = ()

    @property
    def pages(self) -> tuple[str, ...]:
        return self.text.pages if self.text is not None and self.text.status == OK else ()

    @property
    def normalized_pages(self) -> tuple[str, ...]:
        """Pages normalized once for matching (same length as ``pages``); computed when the text is read."""
        return self.normalized


def classify_documents(case: StoredCase) -> tuple[CaseDocument, ...]:
    """Every protocol with its document kind ("" when no trigger names it)."""
    documents = []
    for protocol in case.protocols:
        record = SourceRecord(SourceKind.DOCUMENT_TITLE, f"protocol:{protocol.protocol_number}", protocol.document_type)
        kinds = [t.document_kind for t, _ in firing_triggers(record, ALL_TRIGGERS) if t.document_kind]
        documents.append(CaseDocument(record.ref, protocol.sei_document_id, protocol.document_type, kinds[0] if kinds else "",
                                      protocol.document_date or protocol.registration_date))
    return tuple(documents)


def read_documents(case: StoredCase, kinds_to_read: frozenset[str], read_text: TextReader) -> tuple[CaseDocument, ...]:
    """Classified documents; those of a wanted kind that are public, not cancelled and downloaded also carry their text."""
    protocols = {f"protocol:{p.protocol_number}": p for p in case.protocols}
    documents = []
    for document in classify_documents(case):
        protocol = protocols[document.source_ref]
        wanted = document.kind in kinds_to_read and not protocol.is_cancelled and protocol.current_file_path
        documents.append(_with_text(document, read_text(protocol)) if wanted else document)
    return tuple(documents)


def _with_text(document: CaseDocument, text: DocumentText) -> CaseDocument:
    normalized = tuple(normalize_for_matching(page) for page in text.pages) if text.status == OK else ()
    return CaseDocument(document.source_ref, document.sei_document_id, document.title, document.kind, document.date, text, normalized)
