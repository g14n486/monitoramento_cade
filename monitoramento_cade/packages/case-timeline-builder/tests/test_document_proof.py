"""Where a value was read: the text runs of each page with their boxes, and a quoted passage resolved to its box on the page."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from synthetic_pdf import LEFT_MARGIN, PAGE_HEIGHT, PAGE_WIDTH, write_pdf
from case_timeline_builder.extraction import text_positions
from case_timeline_builder.extraction.document_proof import FOUND, NOT_FOUND, NOT_A_PDF, PAGE_OUT_OF_RANGE, locate_passage
from case_timeline_builder.extraction.text_positions import read_text_runs
from case_timeline_builder.extraction.text_store import TextStore

PAGES = [[(100, "Despacho SG"), (700, "Advogado OAB/SP 123.456")], [(100, "Advogado OAB/RJ 9.999")]]


class TextRunTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp())
        self.pdf = write_pdf(self.root / "peca.pdf", PAGES)
        self.store = TextStore(self.root / "textos")

    def test_each_page_keeps_its_text_runs_with_boxes_measured_from_the_top(self) -> None:
        runs = read_text_runs(self.pdf, "pdf", "abc", self.store)
        self.assertEqual(len(runs), 2)
        oab = next(run for run in runs[0] if "OAB" in run.text)
        self.assertLess(oab.box[1], 700)
        self.assertGreater(oab.box[3], 690)
        self.assertGreaterEqual(oab.box[0], LEFT_MARGIN - 1)

    def test_runs_read_once_are_kept_and_not_read_again(self) -> None:
        first = read_text_runs(self.pdf, "pdf", "abc", self.store)
        with mock.patch.object(text_positions, "_runs_of_pdf", side_effect=AssertionError("lido de novo")):
            self.assertEqual(read_text_runs(self.pdf, "pdf", "abc", self.store), first)

    def test_a_file_that_is_not_a_pdf_has_no_runs(self) -> None:
        page = self.root / "peca.html"
        page.write_text("<p>texto</p>", encoding="utf-8")
        self.assertEqual(read_text_runs(page, "html", "def", self.store), ())


class PassageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.pdf = write_pdf(Path(tempfile.mkdtemp()) / "peca.pdf", PAGES)

    def test_a_passage_resolves_to_its_box_on_the_page(self) -> None:
        proof = locate_passage(self.pdf, "pdf", 1, "OAB/SP 123.456")
        self.assertEqual(proof.status, FOUND)
        self.assertEqual(proof.page_size, (PAGE_WIDTH, PAGE_HEIGHT))
        (box,) = proof.boxes
        self.assertTrue(box[1] < 700 < box[3] + 2 and box[0] > LEFT_MARGIN)

    def test_spaces_differ_between_extractors_and_are_ignored(self) -> None:
        self.assertEqual(locate_passage(self.pdf, "pdf", 1, "Despacho   SG").status, FOUND)

    def test_a_passage_on_another_page_is_not_found_on_this_one(self) -> None:
        self.assertEqual(locate_passage(self.pdf, "pdf", 1, "OAB/RJ 9.999").status, NOT_FOUND)
        self.assertEqual(locate_passage(self.pdf, "pdf", 2, "OAB/RJ 9.999").status, FOUND)

    def test_a_page_the_file_does_not_have_is_reported(self) -> None:
        self.assertEqual(locate_passage(self.pdf, "pdf", 3, "OAB").status, PAGE_OUT_OF_RANGE)

    def test_an_html_document_has_no_page_geometry(self) -> None:
        self.assertEqual(locate_passage(self.pdf, "html", 1, "OAB").status, NOT_A_PDF)


if __name__ == "__main__":
    unittest.main()
