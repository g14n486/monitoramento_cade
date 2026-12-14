import csv
import importlib.util
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location("gabarito", Path(__file__).resolve().parents[1] / "tools" / "gabarito.py")
gabarito = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(gabarito)

PROCESS = "08700.000001/2026-01"


def _consolidated(path: Path, outcome: str = "aprovado_sem_restricoes") -> None:
    with closing(sqlite3.connect(path)) as connection:
        connection.executescript(
            "CREATE TABLE processo (id_sei_process TEXT, id_case TEXT, is_principal INTEGER);"
            "CREATE TABLE caso (id_case TEXT, case_class TEXT, rito TEXT, closed_on TEXT);"
            "CREATE TABLE caso_resultado (id_sei_process TEXT, resultado TEXT, id_sei_document TEXT, ordem_desc INTEGER);"
            "CREATE TABLE parte (id_sei_process TEXT, party_name TEXT, role TEXT);"
            "CREATE TABLE caso_participacao (id_case TEXT, entity_name TEXT, person_name TEXT, party_name TEXT, relation TEXT);"
            f"INSERT INTO processo VALUES ('{PROCESS}', 'c1', 1); INSERT INTO caso VALUES ('c1', 'AC', 'sumario', '2026-03-01');"
            f"INSERT INTO caso_resultado VALUES ('{PROCESS}', '{outcome}', '55', 1);"
            f"INSERT INTO parte VALUES ('{PROCESS}', 'Empresa A', 'requerente'), ('{PROCESS}', 'Fulano', 'requerente');"
            "INSERT INTO caso_participacao VALUES ('c1', 'Banca', 'Beltrana', 'Empresa A', 'representacao');")
        connection.commit()


def _fill(sheet: Path, answers: dict[tuple[str, str], str], extra: tuple = ()) -> None:
    with sheet.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        row["valor_correto"] = answers.get((row["campo"], row["item"]), row["valor_correto"])
    rows.extend(dict(zip(gabarito.COLUMNS, values, strict=True)) for values in extra)
    with sheet.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, gabarito.COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


class GabaritoTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base, self.sheet = Path(directory.name) / "consolidado.sqlite3", Path(directory.name) / "gabarito.csv"
        _consolidated(self.base)

    def test_the_template_lists_each_fact_with_the_system_value_and_no_answer(self) -> None:
        total, checked = gabarito.write_template(self.base, self.sheet)
        rows = {(r["campo"], r["item"]): r for r in gabarito.read_sheet(self.sheet).values()}
        self.assertEqual((total, checked), (7, 0))
        self.assertEqual((rows[("desfecho", "")]["valor_do_sistema"], rows[("desfecho", "")]["documento"]), ("aprovado_sem_restricoes", "55"))
        self.assertEqual(rows[("representacao", "Beltrana -> Empresa A")]["valor_correto"], "")

    def test_an_empty_sheet_measures_nothing(self) -> None:
        gabarito.write_template(self.base, self.sheet)
        self.assertEqual(gabarito.evaluate(self.base, self.sheet), {})

    def test_right_wrong_missed_and_false_positive_are_counted_per_field(self) -> None:
        gabarito.write_template(self.base, self.sheet)
        _fill(self.sheet, {("desfecho", ""): "aprovado_com_restricoes", ("classe", ""): "AC", ("papel_da_parte", "Fulano"): gabarito.NOT_APPLICABLE},
              extra=((PROCESS, "papel_da_parte", "Empresa B", "", "77", "requerente", "pessoa", ""),))
        self.assertEqual(gabarito.evaluate(self.base, self.sheet), {
            "classe": {"conferidas": 1, "certas": 1}, "desfecho": {"conferidas": 1, "erradas": 1},
            "papel_da_parte": {"conferidas": 2, "falso_positivo": 1, "nao_achadas": 1}})

    def test_regenerating_keeps_what_the_person_wrote_and_measures_the_new_system(self) -> None:
        gabarito.write_template(self.base, self.sheet)
        _fill(self.sheet, {("desfecho", ""): "aprovado_com_restricoes"})
        self.base.unlink()
        _consolidated(self.base, outcome="aprovado_com_restricoes")
        self.assertEqual(gabarito.write_template(self.base, self.sheet), (7, 1))
        self.assertEqual(gabarito.evaluate(self.base, self.sheet), {"desfecho": {"conferidas": 1, "certas": 1}})


if __name__ == "__main__":
    unittest.main()
