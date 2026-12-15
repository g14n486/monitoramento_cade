import tempfile
from dataclasses import replace
import unittest
from pathlib import Path

from case_timeline_builder.domain.editable_tables import EditableTableError
from case_timeline_builder.extraction.reading_table import load_reading_table
from case_timeline_builder.logic_fingerprint import logic_fingerprint
from case_timeline_builder.triggers import ALL_TRIGGERS

HEADER = "perfil;finalidade;tipos_de_documento\n"
EVERY_PROFILE = ("ac", "pa")


def complete_table(profiles=EVERY_PROFILE) -> str:
    return HEADER + "".join(f"{p};identificacao_das_partes;edital|parecer\n{p};consultoria_economica;parecer_economico\n{p};escritorio_de_direito;procuracao\n"
                            for p in profiles)


class ReadingTableTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "leitura_por_perfil.csv"

    def load(self, content: str):
        self.path.write_text(content, encoding="utf-8")
        return load_reading_table(self.path, EVERY_PROFILE)

    def test_each_profile_says_what_to_read_to_identify_parties_and_to_find_each_kind_of_third_party(self) -> None:
        table = self.load(complete_table())
        self.assertEqual(table.party_identification["ac"], ("edital", "parecer"))
        self.assertEqual(table.third_parties["pa"], {"consultoria_economica": ("parecer_economico",), "escritorio_de_direito": ("procuracao",)})

    def test_an_unknown_profile_is_refused(self) -> None:
        with self.assertRaisesRegex(EditableTableError, r"linha 8: .*perfil 'cartel'"):
            self.load(complete_table() + "cartel;identificacao_das_partes;edital\n")

    def test_an_unknown_purpose_is_refused(self) -> None:
        with self.assertRaisesRegex(EditableTableError, r"linha 8: .*finalidade 'rito'"):
            self.load(complete_table() + "ac;rito;edital\n")

    def test_a_profile_and_purpose_given_twice_is_refused(self) -> None:
        with self.assertRaisesRegex(EditableTableError, r"linha 8: .*ac.*identificacao_das_partes.*mais de uma vez"):
            self.load(complete_table() + "ac;identificacao_das_partes;edital\n")

    def test_a_profile_missing_a_purpose_is_refused_so_no_case_reads_nothing_in_silence(self) -> None:
        with self.assertRaisesRegex(EditableTableError, r"leitura_por_perfil.csv: .*pa.*escritorio_de_direito"):
            self.load(complete_table(("ac",)) + "pa;identificacao_das_partes;edital\npa;consultoria_economica;estudo\n")


class FingerprintCoversReadingTests(unittest.TestCase):
    def test_what_each_profile_reads_is_part_of_the_logic_fingerprint(self) -> None:
        from case_timeline_builder.extraction.search_scope import READING_TABLE
        narrower = replace(READING_TABLE, party_identification={**READING_TABLE.party_identification, "ac": ()})
        self.assertNotEqual(logic_fingerprint(ALL_TRIGGERS, reading=READING_TABLE), logic_fingerprint(ALL_TRIGGERS, reading=narrower))


if __name__ == "__main__":
    unittest.main()
