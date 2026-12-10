"""The collector's skipped document types must never be a kind the timeline reads: skipping saves requests, not information."""

import unittest
from pathlib import Path

from case_timeline_builder.analysis.reading_scope import document_kinds_to_read
from case_timeline_builder.extraction.case_documents import document_kind_of_title
from case_timeline_builder.extraction.search_scope import OBSERVATION_DOCUMENT_KINDS, PARTICIPATION_DOCUMENT_KINDS
from sei_collector.settings import load_collector_config

CONFIG = Path(__file__).resolve().parent.parent / "config.toml"


def kinds_read_by_any_case() -> frozenset[str]:
    kinds: set[str] = set()
    for profile in OBSERVATION_DOCUMENT_KINDS:
        kinds |= document_kinds_to_read(profile, set(PARTICIPATION_DOCUMENT_KINDS[profile]))
    return frozenset(kinds)


class SkippedDocumentTypesTests(unittest.TestCase):
    def test_no_skipped_type_is_read_by_the_timeline(self) -> None:
        skipped = load_collector_config(CONFIG).collection.skip_document_types
        self.assertTrue(skipped, "config.toml deveria listar tipos de peça fora do download")
        read = kinds_read_by_any_case()
        for document_type in skipped:
            for title in (document_type, f"{document_type} 123"):
                with self.subTest(title=title):
                    kind = document_kind_of_title(title)
                    self.assertNotIn(kind, read, f"{title!r} vira {kind!r}, que a linha do tempo lê")


if __name__ == "__main__":
    unittest.main()
