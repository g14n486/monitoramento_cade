import sys
import unicodedata
import unittest

from document_text.text_matching import normalize_for_matching


def _reference_normalization(character: str) -> str:
    """The original per-character definition the fast version must reproduce exactly."""
    decomposed = unicodedata.normalize("NFD", character)
    return (decomposed[0] if decomposed else character).lower()


class NormalizeForMatchingTests(unittest.TestCase):
    def test_accents_and_case_are_removed(self) -> None:
        self.assertEqual(normalize_for_matching("Concentração SUMÁRIO"), "concentracao sumario")

    def test_length_never_changes_so_spans_map_back_to_the_original(self) -> None:
        text = "İstanbul ǅ Ação ß ﬁ"
        self.assertEqual(len(normalize_for_matching(text)), len(text))

    def test_every_code_point_matches_the_reference_definition(self) -> None:
        mismatches = []
        for code_point in range(sys.maxunicode + 1):
            if 0xD800 <= code_point <= 0xDFFF:
                continue
            character = chr(code_point)
            if normalize_for_matching(character) != _reference_normalization(character):
                mismatches.append(hex(code_point))
        self.assertEqual(mismatches, [])


if __name__ == "__main__":
    unittest.main()
