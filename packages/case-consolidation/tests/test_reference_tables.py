import tempfile
import unittest
from pathlib import Path

from case_consolidation.reference_tables import ReferenceTableError, StageProof, read_document_categories, read_stages

HEADER = "classe;rito;ordem;etapa;orgao;eventos;tipos_de_documento;papel_do_autor;descricao\n"


def written(text: str) -> Path:
    directory = tempfile.mkdtemp()
    path = Path(directory) / "tabela.csv"
    path.write_text(text, encoding="utf-8")
    return path


class StageTableTests(unittest.TestCase):
    def test_the_tables_shipped_with_the_package_are_read_without_error(self) -> None:
        self.assertTrue(read_stages())
        self.assertTrue(read_document_categories())

    def test_an_event_may_require_the_value_it_carries_and_a_document_who_registered_it(self) -> None:
        stage, = read_stages(written(HEADER + "PA;;4;Instauração do PA;superintendencia_geral;instauracao=PA;parecer;procuradoria;x\n"))
        self.assertEqual(stage.proofs, (StageProof("evento", "instauracao", "PA"), StageProof("documento", "parecer", author_role="procuradoria")))

    def test_a_stage_nothing_proves_is_refused_with_its_line(self) -> None:
        with self.assertRaisesRegex(ReferenceTableError, "linha 2"):
            read_stages(written(HEADER + "PA;;1;Autuação;apoio_administrativo;;;;x\n"))

    def test_two_stages_of_one_class_in_the_same_order_are_refused(self) -> None:
        with self.assertRaisesRegex(ReferenceTableError, "duas etapas de ordem 1"):
            read_stages(written(HEADER + "PA;;1;A;tribunal;autuacao;;;x\nPA;;1;B;tribunal;autuacao;;;x\n"))

    def test_an_unknown_rite_is_refused(self) -> None:
        with self.assertRaisesRegex(ReferenceTableError, "rito 'rapido'"):
            read_stages(written(HEADER + "AC;rapido;1;A;tribunal;autuacao;;;x\n"))

    def test_a_kind_of_document_given_two_categories_is_refused(self) -> None:
        with self.assertRaisesRegex(ReferenceTableError, "repetido"):
            read_document_categories(written("tipo_de_documento;categoria\nparecer;parecer\nparecer;decisao\n"))


if __name__ == "__main__":
    unittest.main()
