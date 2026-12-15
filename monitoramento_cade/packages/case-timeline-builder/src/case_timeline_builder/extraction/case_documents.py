"""The documents of a case that are worth reading: their kind, their text, ready to be searched."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from cade_case_store.models import StoredCase, StoredProtocol
from text_tools.text_matching import normalize_for_matching
from case_timeline_builder.extraction.document_text import OK, DocumentText, read_document_text
from case_timeline_builder.extraction.text_store import TextStore
from case_timeline_builder.entries.entry_builder import firing_triggers
from case_timeline_builder.domain.source_records import SourceKind, SourceRecord
from case_timeline_builder.triggers import ALL_TRIGGERS

TextReader = Callable[[StoredProtocol], DocumentText]


def text_reader(files_root: Path, store: TextStore) -> TextReader:
    """Reads (and keeps in the store, by file hash) the text of a downloaded protocol; ``files_root`` is where ``current_file_path`` starts."""
    def read_text(protocol: StoredProtocol) -> DocumentText:
        return read_document_text(files_root / protocol.current_file_path, protocol.current_file_format, protocol.current_file_sha256, store)
    return read_text


@dataclass(frozen=True, slots=True)
class CaseDocument:
    """A protocol with the kind its title trigger gave it and, when read, its text and why it was not read."""

    source_ref: str
    sei_document_id: str
    title: str
    kind: str
    date: str
    unit: str = ""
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
    return tuple(
        CaseDocument(f"protocol:{protocol.protocol_number}", protocol.sei_document_id, protocol.document_type,
                     document_kind_of_title(protocol.document_type),
                     protocol.document_date or protocol.registration_date, protocol.unit)
        for protocol in case.protocols
    )


def document_kind_of_title(title: str) -> str:
    """The kind the first title trigger gives a document ("" when none names it); the trigger reads only the title."""
    record = SourceRecord(SourceKind.DOCUMENT_TITLE, "title", title)
    kinds = [t.document_kind for t, _ in firing_triggers(record, ALL_TRIGGERS) if t.document_kind]
    return kinds[0] if kinds else ""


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
    return CaseDocument(document.source_ref, document.sei_document_id, document.title, document.kind, document.date, document.unit, text, normalized)
