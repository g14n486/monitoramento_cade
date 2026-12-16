import unittest

from document_text.html_tree import HtmlTree, element_text
from document_text.text_decoding import decode_portal_bytes

# Real bytes from the portal: the page is served as iso-8859-1, but titles typed by users
# carry UTF-8 sequences inside the same line ("\xe1" is latin-1, "\xc3\x81" is UTF-8).
REAL_TITLE_BYTES = b"Question\xe1rio R\xc3\x81DIO E TELEVIS\xc3\x83O RECORD S.A"


class DecodePortalBytesTests(unittest.TestCase):
    def test_utf8_islands_inside_a_latin1_page_are_decoded_as_utf8(self) -> None:
        self.assertEqual(decode_portal_bytes(REAL_TITLE_BYTES), "Questionário RÁDIO E TELEVISÃO RECORD S.A")

    def test_plain_latin1_text_is_unchanged(self) -> None:
        self.assertEqual(decode_portal_bytes("Procuração – Pátria".encode("windows-1252")), "Procuração – Pátria")

    def test_an_incomplete_utf8_sequence_stays_windows_1252(self) -> None:
        # \xe3 would start a 3-byte UTF-8 sequence, but only one continuation byte follows:
        # it is "ã" followed by an en dash (\x96), not a UTF-8 character.
        self.assertEqual(decode_portal_bytes(b"Fus\xe3\x96 SG"), "Fusã– SG")

    def test_bytes_undefined_in_windows_1252_are_kept_instead_of_replaced(self) -> None:
        decoded = decode_portal_bytes(b"a\x81b")
        self.assertNotIn("�", decoded)
        self.assertEqual(len(decoded), 3)

    def test_a_valid_utf8_document_is_decoded_as_utf8(self) -> None:
        self.assertEqual(decode_portal_bytes("Ação – Fusão".encode("utf-8")), "Ação – Fusão")


class HtmlTreeCharsetTests(unittest.TestCase):
    def test_declared_iso_8859_1_page_with_utf8_islands_is_repaired(self) -> None:
        tree = HtmlTree(b"<p>" + REAL_TITLE_BYTES + b"</p>", "iso-8859-1").root
        self.assertEqual(element_text(tree), "Questionário RÁDIO E TELEVISÃO RECORD S.A")

    def test_page_without_declared_charset_uses_the_same_repair(self) -> None:
        tree = HtmlTree(b"<p>" + REAL_TITLE_BYTES + b"</p>").root
        self.assertEqual(element_text(tree), "Questionário RÁDIO E TELEVISÃO RECORD S.A")


if __name__ == "__main__":
    unittest.main()
