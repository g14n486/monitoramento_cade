import tempfile
import unittest
from pathlib import Path

from cade_shared.atomic_files import write_file_atomically
from cade_shared.html_tree import HtmlTree, element_text
from cade_shared.http_models import HttpResponse
from cade_shared.process_numbers import format_process_number, normalize_process_number


class ReusableComponentTests(unittest.TestCase):
    def test_process_number_has_the_same_identity_in_both_formats(self):
        self.assertEqual(normalize_process_number("08700.002228/2024-34"), "08700002228202434")
        self.assertEqual(format_process_number("08700002228202434"), "08700.002228/2024-34")

    def test_html_text_keeps_text_between_nested_elements(self):
        page = HtmlTree(b"<p>Pedido <strong>publico</strong> recebido</p>")
        self.assertEqual(element_text(page.root), "Pedido publico recebido")

    def test_atomic_file_writer_accepts_bytes_and_existing_files(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "document.pdf"
            write_file_atomically(target, b"%PDF-original")
            copy = Path(directory) / "copies" / "document.pdf"
            write_file_atomically(copy, target)
            self.assertEqual(copy.read_bytes(), b"%PDF-original")
            self.assertEqual(list(copy.parent.glob("*.part")), [])

    def test_http_response_reads_and_removes_its_temporary_file(self):
        with tempfile.TemporaryDirectory() as directory:
            download = Path(directory) / "download.part"
            download.write_bytes(b"document")
            response = HttpResponse("https://example.org/document", download, "application/pdf")
            self.assertEqual(response.read(3), b"doc")
            response.close()
            self.assertFalse(download.exists())
