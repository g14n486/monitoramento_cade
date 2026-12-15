"""The text store: extracted texts kept with the data, and a text already extracted is never extracted again when the store moves."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from run_toolkit.config import PathsConfig
from case_timeline_builder.extraction import document_text
from case_timeline_builder.extraction.document_text import read_document_text
from case_timeline_builder.extraction.text_store import TextStore, text_store_of

PAGE = "<html><body><p>Despacho de instauração do inquérito administrativo</p></body></html>"


class TextStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp())
        self.page = self.root / "peca.html"
        self.page.write_text(PAGE, encoding="utf-8")

    def test_the_store_lives_with_the_data_and_remembers_the_old_cache(self) -> None:
        paths = PathsConfig(data=self.root / "data", cache=self.root / "cache", logs=self.root / "logs", dict_dir=self.root / "dict")
        self.assertEqual(text_store_of(paths), TextStore(self.root / "data/textos", self.root / "cache/text"))

    def test_a_text_extracted_into_the_old_cache_is_moved_without_extracting_again(self) -> None:
        old = TextStore(self.root / "cache/text")
        first = read_document_text(self.page, "html", "abc", old)
        new = TextStore(self.root / "data/textos", self.root / "cache/text")
        with mock.patch.object(document_text, "_extract", side_effect=AssertionError("extraído de novo")):
            again = read_document_text(self.page, "html", "abc", new)
        self.assertEqual(again, first)
        self.assertEqual([p.parent for p in (self.root / "data/textos").iterdir()], [self.root / "data/textos"])

    def test_a_text_never_extracted_is_written_only_to_the_new_store(self) -> None:
        store = TextStore(self.root / "data/textos", self.root / "cache/text")
        read_document_text(self.page, "html", "def", store)
        self.assertEqual(len(list((self.root / "data/textos").iterdir())), 1)
        self.assertFalse((self.root / "cache/text").exists())


if __name__ == "__main__":
    unittest.main()
