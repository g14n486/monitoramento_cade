import unittest

from document_text.html_tree import COMMENT_ID_ATTRIBUTE, HtmlTree, element_text, elements_with_class


class HtmlTreeTests(unittest.TestCase):
    def test_html_tree_preserves_nested_text_and_class_lookup(self) -> None:
        tree = HtmlTree(b"<div class='card'>Pedido <strong>publico</strong></div>").root
        card = next(elements_with_class(tree, "card"))
        self.assertEqual(element_text(card), "Pedido publico")

    def test_html_tree_decodes_with_declared_charset_and_exposes_numeric_comments(self) -> None:
        body = "<!-- 42 -->\n<tr><td>Concentração</td></tr><!-- not a number --><tr><td>x</td></tr>".encode("iso-8859-1")
        tree = HtmlTree(body, "iso-8859-1").root
        rows = list(tree.iter("tr"))
        self.assertEqual(element_text(rows[0]), "Concentração")
        self.assertEqual(rows[0].get(COMMENT_ID_ATTRIBUTE), "42")
        self.assertIsNone(rows[1].get(COMMENT_ID_ATTRIBUTE))

    def test_iso_8859_1_label_is_read_as_windows_1252_like_browsers_do(self) -> None:
        tree = HtmlTree("<p>Pátria – Fundo</p>".encode("windows-1252"), "iso-8859-1").root
        self.assertEqual(element_text(tree), "Pátria – Fundo")


if __name__ == "__main__":
    unittest.main()
