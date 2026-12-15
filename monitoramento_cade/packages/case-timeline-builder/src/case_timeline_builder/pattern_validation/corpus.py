"""Every downloaded document with its text, labelled with the split of its case. Reads the base only."""

import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from case_timeline_builder.extraction.document_text import read_document_text
from case_timeline_builder.extraction.text_store import TextStore
from case_timeline_builder.pattern_validation.split import CaseSplit

_DOCUMENTS_SQL = """
SELECT c.formatted_number, 'protocol:' || p.sei_document_id, coalesce(d.document_kind, ''), p.document_type, p.current_file_path,
       p.current_file_format, p.current_file_sha256
FROM case_protocols p JOIN cases c USING (case_id)
LEFT JOIN case_timeline_documents d ON d.case_id = p.case_id AND d.source_ref = 'protocol:' || p.sei_document_id
WHERE p.current_file_path <> '' AND p.current_file_format IN ('pdf', 'html')
ORDER BY c.formatted_number, p.sei_document_id
"""


@dataclass(frozen=True, slots=True)
class CorpusDocument:
    case_number: str
    split: str
    source_ref: str
    kind: str
    title: str
    pages: tuple[str, ...]


def corpus(connection: sqlite3.Connection, split: CaseSplit, files_root: Path, text_store: TextStore) -> Iterator[CorpusDocument]:
    """All downloaded pdf and html files, not only the kinds the build reads: a pattern is measured where it may occur."""
    for case_number, source_ref, kind, title, path, file_format, sha256 in connection.execute(_DOCUMENTS_SQL):
        text = read_document_text(files_root / path, file_format, sha256, text_store)
        yield CorpusDocument(case_number, split.of(case_number), source_ref, kind, title, text.pages)
