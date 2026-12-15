import tempfile
import unittest
from pathlib import Path

from case_timeline_builder.domain.dictionaries import KIND_ECONOMIC_CONSULTANCY, KIND_LAW_FIRM, DictionaryError, load_dictionaries

LAW_FIRMS = "nome;apelidos;dominios;pessoas\nXavier Advogados;Xavier|XAV;xavier.adv.br|xyz.adv.br;Ana Paula Xavier|José Xavier Filho\n"
CONSULTANCIES = "nome;apelidos;dominios;pessoas\nLCA Consultores;LCA Consultoria|LCA;lca.com.br;Maria da Silva Souza\n"


class DictionaryFilesTestCase(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)

    def write(self, name: str, content: str, encoding: str = "utf-8") -> None:
        (self.directory / name).write_text(content, encoding=encoding)

    def load(self):
        return load_dictionaries(self.directory)


class LoadingTests(DictionaryFilesTestCase):
    def test_a_missing_folder_is_an_error_not_empty_dictionaries(self) -> None:
        """A build with no dictionaries would silently delete every participation of every case."""
        with self.assertRaisesRegex(DictionaryError, "nao-existe"):
            load_dictionaries(self.directory / "nao-existe")

    def test_term_topics_keep_their_terms_and_the_kinds_they_are_limited_to(self) -> None:
        self.write("termos_de_rito.csv", "assunto;termos;tipos_de_documento\nrito_ordinario;rito ordinário|procedimento ordinário;despacho_sg|parecer\ncomplexidade;complexo;\n")
        ordinary, complexity = self.load().topics
        self.assertEqual((ordinary.subject, ordinary.terms, ordinary.document_kinds), ("rito_ordinario", ("rito ordinário", "procedimento ordinário"), ("despacho_sg", "parecer")))
        self.assertEqual(complexity.document_kinds, ())

    def test_missing_files_in_an_existing_folder_give_empty_dictionaries(self) -> None:
        self.assertEqual(self.load().entities, ())

    def test_the_file_decides_the_kind_and_the_people_belong_to_their_row(self) -> None:
        self.write("escritorios_de_direito.csv", LAW_FIRMS), self.write("consultorias_economicas.csv", CONSULTANCIES)
        dictionaries = self.load()
        firm, consultancy = dictionaries.entities
        self.assertEqual((firm.name, firm.kind, firm.aliases, firm.domains, firm.people),
                         ("Xavier Advogados", KIND_LAW_FIRM, ("Xavier", "XAV"), ("xavier.adv.br", "xyz.adv.br"), ("Ana Paula Xavier", "José Xavier Filho")))
        self.assertEqual((consultancy.kind, consultancy.people), (KIND_ECONOMIC_CONSULTANCY, ("Maria da Silva Souza",)))

    def test_an_entity_is_found_by_name_or_alias_ignoring_accents_and_case(self) -> None:
        self.write("consultorias_economicas.csv", CONSULTANCIES)
        dictionaries = self.load()
        self.assertEqual(dictionaries.entity_called("lca").name, "LCA Consultores")
        self.assertEqual(dictionaries.entity_called("lca consultôres").name, "LCA Consultores")
        self.assertIsNone(dictionaries.entity_called("Outra"))

    def test_comma_separated_files_with_a_byte_order_mark_are_accepted(self) -> None:
        self.write("escritorios_de_direito.csv", LAW_FIRMS.replace(";", ","), encoding="utf-8-sig")
        self.assertEqual(self.load().entities[0].domains, ("xavier.adv.br", "xyz.adv.br"))

    def test_the_fingerprint_changes_when_any_dictionary_changes(self) -> None:
        self.write("escritorios_de_direito.csv", LAW_FIRMS)
        before = self.load().fingerprint
        self.write("escritorios_de_direito.csv", LAW_FIRMS + "Abc Advogados;;abc.com;\n")
        self.assertNotEqual(before, self.load().fingerprint)


class ValidationTests(DictionaryFilesTestCase):
    def assert_error(self, name: str, content: str, *fragments: str) -> None:
        self.write(name, content)
        with self.assertRaises(DictionaryError) as raised:
            self.load()
        for fragment in fragments:
            self.assertIn(fragment, str(raised.exception))

    def test_errors_name_the_file_and_the_line(self) -> None:
        self.assert_error("escritorios_de_direito.csv", "nome;apelidos;dominios;pessoas\nAbc;;abc@x.com;\n", "escritorios_de_direito.csv, linha 2", "domínio", "abc@x.com")

    def test_a_person_needs_a_full_name_not_a_single_word(self) -> None:
        self.assert_error("consultorias_economicas.csv", "nome;apelidos;dominios;pessoas\nLCA;;;Maria|Ana Souza\n", "linha 2", "nome completo", "Maria")

    def test_the_same_name_in_two_files_is_refused(self) -> None:
        self.write("escritorios_de_direito.csv", "nome;apelidos;dominios;pessoas\nXavier;;;\n")
        self.assert_error("consultorias_economicas.csv", "nome;apelidos;dominios;pessoas\nxavier;;;\n", "mais de uma vez")

    def test_a_term_topic_without_terms_is_rejected_with_its_line(self) -> None:
        self.assert_error("termos_de_rito.csv", "assunto;termos;tipos_de_documento\nrito_ordinario;;\n", "termos_de_rito.csv, linha 2", "termo")

    def test_missing_columns_are_reported_by_name(self) -> None:
        self.assert_error("escritorios_de_direito.csv", "nome;apelidos\nA;B\n", "colunas", "dominios", "pessoas")


if __name__ == "__main__":
    unittest.main()
