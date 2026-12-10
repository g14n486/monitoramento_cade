"""Checks of a value's own format: a cited process with a wrong check digit, a CNAE whose division does not exist."""

import unittest
from dataclasses import replace

from case_timeline_builder.checks.context_checks import ALERT
from case_timeline_builder.checks.format_checks import CHECK_DIGIT, CNAE_DIVISION, check_formats
from case_timeline_builder.domain.dictionaries import CnaeSection, Dictionaries
from case_timeline_builder.extraction.values.extractors import EXTRACTORS
from case_timeline_builder.extraction.values.observations import Observation

SECTORS = Dictionaries(sectors=(CnaeSection("C", "Indústrias de transformação", 10, 33), CnaeSection("D", "Eletricidade e gás", 35, 35)))
CITED = Observation("processo_citado", "08700.002228/2024-34", "protocol:1", "1", 2, None, "", (), "", "08700.002228/2024-34", "conforme o processo",
                    "processo_citado", "hypothesis")
CNAE = replace(CITED, kind="cnae", value="1066-0/00", matched_text="1066-0-00", extractor_id="cnae_variante")


class FormatCheckTests(unittest.TestCase):
    def test_a_cited_process_with_the_right_check_digits_says_nothing(self) -> None:
        self.assertEqual(check_formats((CITED,), SECTORS), ())

    def test_a_cited_process_with_a_wrong_check_digit_is_an_alert_with_the_expected_digits(self) -> None:
        (check,) = check_formats((replace(CITED, value="08700.002228/2024-35"),), SECTORS)
        self.assertEqual((check.check_id, check.result), (CHECK_DIGIT, ALERT))
        self.assertIn("34", check.detail)

    def test_a_cnae_of_an_existing_division_says_nothing(self) -> None:
        self.assertEqual(check_formats((CNAE,), SECTORS), ())

    def test_a_cnae_of_a_division_no_section_has_is_an_alert(self) -> None:
        (check,) = check_formats((replace(CNAE, value="3411-0/00"),), SECTORS)
        self.assertEqual((check.check_id, check.result), (CNAE_DIVISION, ALERT))

    def test_without_the_sections_table_a_cnae_is_not_judged(self) -> None:
        self.assertEqual(check_formats((replace(CNAE, value="3411-0/00"),), Dictionaries()), ())


class CnaeSpellingTests(unittest.TestCase):
    """Spellings seen in development cases (1066-0-00, 61.10-8/01, 3513- 1/00); none of them is a second reading of the exact forms."""

    def readings(self, text: str) -> list[str]:
        return [value for e in EXTRACTORS if e.kind == "cnae" for m in e.pattern.finditer(text) if (value := e.normalize(m))]

    def test_each_variant_reads_as_the_same_subclass(self) -> None:
        self.assertEqual(self.readings("CNAE 1066-0-00"), ["1066-0/00"])
        self.assertEqual(self.readings("CNAE 61.10-8/01"), ["6110-8/01"])
        self.assertEqual(self.readings("CNAE 3513- 1/00"), ["3513-1/00"])

    def test_the_exact_forms_are_read_once(self) -> None:
        self.assertEqual(self.readings("4711-3/02 e 47.11-3-02"), ["4711-3/02", "4711-3/02"])

    def test_a_process_number_or_a_date_is_not_a_cnae(self) -> None:
        self.assertEqual(self.readings("processo 08700.003978/2026-95 de 2026-05-01"), [])


if __name__ == "__main__":
    unittest.main()
