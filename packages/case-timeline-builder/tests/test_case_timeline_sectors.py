import tempfile
import unittest
from pathlib import Path

from case_timeline_builder.domain.dictionaries import DictionaryError, load_dictionaries

REAL_DICT = Path(__file__).resolve().parents[3] / "dict"
HEADER = "secao;nome;divisao_de;divisao_ate\n"


def load_sectors(content: str):
    with tempfile.TemporaryDirectory() as directory:
        (Path(directory) / "setores_cnae.csv").write_text(HEADER + content, encoding="utf-8")
        return load_dictionaries(Path(directory))


class SectorDictionaryTests(unittest.TestCase):
    def test_a_cnae_is_placed_in_the_section_whose_division_range_holds_its_first_two_digits(self) -> None:
        sectors = load_sectors("C;Indústrias de transformação;10;33\nG;Comércio;45;47\n")
        self.assertEqual(sectors.sector_of("4634-6/01").section, "G")
        self.assertEqual(sectors.sector_of("1012-1/01").name, "Indústrias de transformação")

    def test_a_cnae_outside_every_range_or_not_a_cnae_has_no_sector(self) -> None:
        sectors = load_sectors("C;Indústrias de transformação;10;33\n")
        self.assertIsNone(sectors.sector_of("4634-6/01"))
        self.assertIsNone(sectors.sector_of("sem cnae"))

    def test_ranges_that_overlap_are_refused_naming_the_file_and_line(self) -> None:
        with self.assertRaisesRegex(DictionaryError, r"setores_cnae.csv, linha 3"):
            load_sectors("C;Indústrias;10;33\nG;Comércio;30;47\n")

    def test_a_range_that_ends_before_it_starts_is_refused(self) -> None:
        with self.assertRaisesRegex(DictionaryError, "linha 2"):
            load_sectors("C;Indústrias;33;10\n")

    def test_the_official_file_covers_the_87_divisions_of_cnae_2_in_21_sections(self) -> None:
        sectors = load_dictionaries(REAL_DICT).sectors
        self.assertEqual(len(sectors), 21)
        self.assertEqual(sum(s.division_to - s.division_from + 1 for s in sectors), 87)

    def test_changing_the_sectors_changes_the_dictionary_fingerprint(self) -> None:
        self.assertNotEqual(load_sectors("C;Indústrias;10;33\n").fingerprint, load_sectors("C;Indústrias;10;32\n").fingerprint)


class LegalDeadlineDictionaryTests(unittest.TestCase):
    def load(self, content: str):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "prazos_legais.csv").write_text("chave;dias;base_legal\n" + content, encoding="utf-8")
            return load_dictionaries(Path(directory))

    def test_a_deadline_is_kept_with_the_law_that_sets_it(self) -> None:
        (deadline,) = self.load("ordinario;240;Lei 12.529/2011, art. 88, § 2º\n").legal_deadlines
        self.assertEqual((deadline.key, deadline.days, deadline.legal_basis), ("ordinario", 240, "Lei 12.529/2011, art. 88, § 2º"))

    def test_a_deadline_without_a_legal_basis_is_refused_because_nobody_could_check_it(self) -> None:
        with self.assertRaisesRegex(DictionaryError, "prazos_legais.csv, linha 2: .*base legal"):
            self.load("ordinario;240;\n")

    def test_days_must_be_a_positive_number(self) -> None:
        with self.assertRaisesRegex(DictionaryError, "linha 2"):
            self.load("ordinario;muitos;Lei 12.529/2011\n")

    def test_the_official_file_only_holds_deadlines_whose_source_was_checked(self) -> None:
        deadlines = {d.key: d.days for d in load_dictionaries(REAL_DICT).legal_deadlines}
        self.assertEqual(deadlines, {"ordinario": 240, "ordinario_prorrogado_pelo_tribunal": 330})


if __name__ == "__main__":
    unittest.main()
