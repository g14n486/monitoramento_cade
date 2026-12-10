"""The ``extract`` and ``mostrar`` commands: they write only to the text store and read the base without changing it."""

import io
import json
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from synthetic_pdf import write_pdf
from case_timeline_builder.cli import main


class ProofCommandTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp())
        (self.root / "dict").mkdir()
        (self.root / "config.toml").write_text('[paths]\ndata = "data"\ncache = "cache"\nlogs = "logs"\ndict = "dict"\n', encoding="utf-8")
        (self.root / "data/arquivos").mkdir(parents=True)
        write_pdf(self.root / "data/arquivos/peca.pdf", [[(100, "Despacho SG"), (700, "Advogado OAB/SP 123.456")]])
        self.database = self.root / "data/cade.sqlite3"
        with sqlite3.connect(self.database) as connection:
            connection.execute("CREATE TABLE cases (case_id INTEGER PRIMARY KEY, formatted_number TEXT)")
            connection.execute("CREATE TABLE case_protocols (case_id INTEGER, sei_document_id TEXT, current_file_path TEXT, current_file_format TEXT,"
                               " current_file_sha256 TEXT)")
            connection.execute("INSERT INTO cases VALUES (1, '08700.000001/2020-01')")
            connection.execute("INSERT INTO case_protocols VALUES (1, '77', 'arquivos/peca.pdf', 'pdf', 'abc')")
            connection.execute("CREATE TABLE case_timeline_participations (case_id INTEGER, document_ref TEXT, page INTEGER, matched_text TEXT)")
            connection.execute("CREATE TABLE case_timeline_observations (case_id INTEGER, kind TEXT, document_ref TEXT, page INTEGER, matched_text TEXT)")
            connection.execute("INSERT INTO case_timeline_observations VALUES (1, 'oab', 'protocol:77', 1, 'OAB/SP 123.456')")
            connection.execute("INSERT INTO case_timeline_participations VALUES (1, 'protocol:77', 1, 'Escritório Ausente')")

    def run_command(self, *argv: str) -> tuple[int, dict]:
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            code = main([*argv, "--config", str(self.root / "config.toml")])
        return code, json.loads(out.getvalue() or "{}")

    def schema(self) -> list[str]:
        with sqlite3.connect(self.database) as connection:
            return sorted(row[0] for row in connection.execute("SELECT name FROM sqlite_master"))

    def test_extract_keeps_text_and_positions_in_the_store_and_leaves_the_base_as_it_was(self) -> None:
        before = self.schema()
        code, report = self.run_command("extract")
        self.assertEqual(code, 0)
        self.assertEqual(report["documentos"], 1)
        self.assertEqual(report["com_posicoes"], 1)
        self.assertEqual(len(list((self.root / "data/textos").iterdir())), 2)
        self.assertEqual(self.schema(), before)

    def test_show_resolves_a_passage_to_its_box(self) -> None:
        code, proof = self.run_command("mostrar", "protocol:77", "--pagina", "1", "--trecho", "OAB/SP 123.456")
        self.assertEqual(code, 0)
        self.assertEqual(proof["situacao"], "encontrado")
        self.assertTrue(proof["arquivo"].endswith("arquivos/peca.pdf"))
        self.assertEqual(len(proof["caixas"]), 1)

    def test_check_counts_how_many_recorded_passages_resolve_by_origin(self) -> None:
        code, report = self.run_command("mostrar", "--conferir")
        self.assertEqual(code, 0)
        self.assertEqual(report["por_origem"], {"observacao:oab": {"encontrado": 1}, "participacao": {"nao_encontrado": 1}})
        self.assertEqual(report["pdf_com_camada_de_texto"], {"trechos": 2, "encontrados": 1, "fracao": 0.5})


if __name__ == "__main__":
    unittest.main()
