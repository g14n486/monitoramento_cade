"""Validation of reading patterns: a fixed split of cases, hypotheses frozen in code, read-only measurement.

Every page here is synthetic: a page of a test case used as a fixture would leak that case into development.
"""

import io
import json
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from case_timeline_builder.cli import main

from case_timeline_builder.extraction.running_lines import line_key, running_lines
from case_timeline_builder.pattern_validation.corpus import CorpusDocument
from case_timeline_builder.pattern_validation.hypotheses import (dictionary_terms_in_running_lines, mention_multiplication, running_line_coverage,
                                                                 signature_zone)
from case_timeline_builder.pattern_validation.split import DEVELOPMENT, TEST, CaseSplit, SplitError, read_split


_TAGS = ("aaa", "bbb", "ccc", "ddd", "eee", "fff")


def page(index: int, footer: str = "", middle: str = "") -> str:
    """A page whose first and last lines are its own (so only ``footer`` can repeat at the edges), with ``middle`` in the body."""
    tag = _TAGS[index]
    return "\n".join([f"título {tag}", f"{tag} segunda", f"{tag} terceira", middle, f"{tag} meio", f"{tag} quarta", f"{tag} quinta", footer])


def document(case: str, pages: list[str], kind: str = "anexo", split: str = TEST) -> CorpusDocument:
    return CorpusDocument(case_number=case, split=split, source_ref=f"protocol:{len(pages)}", kind=kind, title="", pages=tuple(pages))


class SplitTests(unittest.TestCase):
    def write(self, text: str) -> Path:
        directory = Path(tempfile.mkdtemp())
        path = directory / "divisao.csv"
        path.write_text(text, encoding="utf-8")
        return path

    def test_a_case_not_listed_is_an_unseen_test_case(self) -> None:
        split = read_split(self.write("processo,conjunto,motivo,data\n08700.000001/2020-01,desenvolvimento,inspecionado,2026-12-10\n"))
        self.assertEqual(split.of("08700.000001/2020-01"), DEVELOPMENT)
        self.assertEqual(split.of("08700.000002/2020-02"), TEST)

    def test_a_set_other_than_development_or_test_is_refused(self) -> None:
        with self.assertRaises(SplitError):
            read_split(self.write("processo,conjunto,motivo,data\n08700.000001/2020-01,treino,x,2026-12-10\n"))

    def test_the_split_is_identified_by_the_hash_of_its_file(self) -> None:
        first = read_split(self.write("processo,conjunto,motivo,data\n08700.000001/2020-01,desenvolvimento,a,2026-12-10\n"))
        second = read_split(self.write("processo,conjunto,motivo,data\n08700.000001/2020-01,teste,a,2026-12-10\n"))
        self.assertNotEqual(first.sha256, second.sha256)
        self.assertIsInstance(first, CaseSplit)


class RunningLineTests(unittest.TestCase):
    def test_a_footer_on_most_pages_is_running_even_with_a_changing_page_number(self) -> None:
        pages = [page(n, f"Consultoria Exemplo – Estudos {n + 1}") for n in range(5)]
        self.assertEqual(running_lines(pages), frozenset({"Consultoria Exemplo – Estudos #"}))

    def test_a_short_document_has_no_running_line(self) -> None:
        self.assertEqual(running_lines([page(0, "Rodapé 1"), page(1, "Rodapé 2")]), frozenset())

    def test_a_line_on_few_pages_is_not_running(self) -> None:
        pages = [page(n, "Rodapé raro" if n == 0 else "") for n in range(5)]
        self.assertEqual(running_lines(pages), frozenset())

    def test_the_key_ignores_digits_and_repeated_spaces(self) -> None:
        self.assertEqual(line_key("  Página 3   de 12 "), "Página # de ##")


class HypothesisTests(unittest.TestCase):
    def test_h1_counts_long_documents_with_a_running_line_by_split(self) -> None:
        with_footer = document("A", [page(n, f"Escritório Modelo {n}") for n in range(4)], split=DEVELOPMENT)
        without = document("B", [page(n) for n in range(4)])
        short = document("C", [page(0)])
        result = running_line_coverage([with_footer, without, short])
        self.assertEqual(result[DEVELOPMENT]["documentos_longos"], 1)
        self.assertEqual(result[DEVELOPMENT]["com_linha_corrente"], 1)
        self.assertEqual(result[TEST], {"documentos_longos": 1, "com_linha_corrente": 0, "tipos": {}})

    def test_h1_measures_how_many_dictionary_term_occurrences_fall_on_running_lines(self) -> None:
        pages = [page(n, f"Consultoria Modelo {n}", "a Consultoria Modelo fez o estudo" if n == 0 else "") for n in range(4)]
        result = dictionary_terms_in_running_lines([document("A", pages)], ("Consultoria Modelo",))
        self.assertEqual(result[TEST], {"ocorrencias": 5, "em_linha_corrente": 4})

    def test_h4_measures_the_share_of_oab_numbers_in_the_last_two_pages(self) -> None:
        pages = ["Excelentíssimo", "pedido", "termos em que pede deferimento\nAdvogado OAB/SP 123.456"]
        result = signature_zone([document("A", pages, kind="peticao")], ("peticao",))
        self.assertEqual(result[TEST]["documentos"], 1)
        self.assertEqual(result[TEST]["oab"], 1)
        self.assertEqual(result[TEST]["nas_2_ultimas_paginas"], 1.0)

    def test_h2_compares_mention_rows_with_distinct_occurrences(self) -> None:
        connection = sqlite3.connect(":memory:")
        connection.execute("CREATE TABLE cases (case_id INTEGER PRIMARY KEY, formatted_number TEXT)")
        connection.execute("CREATE TABLE case_timeline_participations (case_id INTEGER, entity_name TEXT, document_ref TEXT, page INTEGER, matched_text TEXT,"
                           " relation TEXT, party_name TEXT)")
        connection.execute("INSERT INTO cases VALUES (1, 'A')")
        connection.executemany("INSERT INTO case_timeline_participations VALUES (1, 'E', 'protocol:1', 2, 'E', 'mencao', ?)", [("P1",), ("P2",), ("P3",)])
        split = CaseSplit({"A": DEVELOPMENT}, "hash")
        result = mention_multiplication(connection, split)
        self.assertEqual(result[DEVELOPMENT], {"linhas": 3, "ocorrencias_distintas": 1, "relacoes": 1})
        self.assertEqual(result[TEST], {"linhas": 0, "ocorrencias_distintas": 0, "relacoes": 0})



class ReadOnlyCommandTests(unittest.TestCase):
    """The command measures the base as it is: it never creates a table, not even the ones the build would."""

    def workspace(self, with_timeline_tables: bool) -> tuple[Path, Path]:
        root = Path(tempfile.mkdtemp())
        (root / "dict").mkdir()
        (root / "config.toml").write_text('[paths]\ndata = "data"\ncache = "cache"\nlogs = "logs"\ndict = "dict"\n', encoding="utf-8")
        (root / "validacao/padroes").mkdir(parents=True)
        (root / "validacao/padroes/divisao.csv").write_text("processo,conjunto,motivo,data\n08700.000001/2020-01,desenvolvimento,visto,2026-12-10\n",
                                                            encoding="utf-8")
        (root / "data").mkdir()
        database = root / "data/cade.sqlite3"
        with sqlite3.connect(database) as connection:
            connection.execute("CREATE TABLE cases (case_id INTEGER PRIMARY KEY, formatted_number TEXT)")
            connection.execute("CREATE TABLE case_protocols (case_id INTEGER, sei_document_id TEXT, document_type TEXT, current_file_path TEXT,"
                               " current_file_format TEXT, current_file_sha256 TEXT)")
            connection.execute("INSERT INTO cases VALUES (1, '08700.000001/2020-01')")
            if with_timeline_tables:
                connection.execute("CREATE TABLE case_timeline_documents (case_id INTEGER, source_ref TEXT, document_kind TEXT)")
                connection.execute("CREATE TABLE case_timeline_participations (case_id INTEGER, entity_name TEXT, document_ref TEXT, page INTEGER,"
                                   " matched_text TEXT, relation TEXT, party_name TEXT)")
        return root, database

    def run_command(self, root: Path) -> tuple[int, str]:
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            code = main(["patterns", "--config", str(root / "config.toml")])
        return code, out.getvalue()

    def schema(self, database: Path) -> list[str]:
        with sqlite3.connect(database) as connection:
            return sorted(row[0] for row in connection.execute("SELECT name FROM sqlite_master"))

    def test_a_base_without_the_timeline_tables_is_refused_and_left_as_it_was(self) -> None:
        root, database = self.workspace(with_timeline_tables=False)
        before = self.schema(database)
        code, _ = self.run_command(root)
        self.assertEqual(code, 1)
        self.assertEqual(self.schema(database), before)

    def test_a_built_base_is_measured_without_any_change_to_its_schema(self) -> None:
        root, database = self.workspace(with_timeline_tables=True)
        before = self.schema(database)
        code, output = self.run_command(root)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output)["divisao"]["desenvolvimento"], ["08700.000001/2020-01"])
        self.assertEqual(self.schema(database), before)


if __name__ == "__main__":
    unittest.main()
