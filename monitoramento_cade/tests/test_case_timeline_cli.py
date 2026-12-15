import io
import json
import sqlite3
import sys
import unittest
from contextlib import closing, redirect_stderr, redirect_stdout
from pathlib import Path

PACKAGES = Path(__file__).resolve().parent.parent / "packages"
# An integration test: it runs the collector against the fake portal and then the builder, so it borrows the collector's test support on purpose.
sys.path.insert(0, str(PACKAGES / "sei-collector" / "tests"))

from case_timeline_builder.cli import main as builder_main  # noqa: E402
from support import WorkspaceTestCase  # noqa: E402

AS_OF = "2026-12-31"


class CaseTimelineCliTests(WorkspaceTestCase):
    def setUp(self) -> None:
        super().setUp()
        (self.cli.root / "dict").mkdir()  # every workspace has the dictionaries folder; a missing one stops the build
        self.cli.invoke("discover", "--type", "summary_merger")

    def builder(self, *args: str) -> tuple[int, object]:
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            code = builder_main([*args, "--config", str(self.cli.config)])
        self.last_error = err.getvalue()
        return code, json.loads(out.getvalue()) if out.getvalue().strip() else None

    def test_build_fills_rows_from_the_collected_case_and_leaves_documents_to_fill(self) -> None:
        code, summary = self.builder("build")
        self.assertEqual((code, summary["cases_built"], summary["cases_skipped"]), (0, 1, 0))
        self.assertGreater(summary["filled_rows"], 0)
        self.assertGreater(summary["rows_to_fill"], 0)

    def test_building_twice_gives_the_same_rows(self) -> None:
        self.builder("build")
        before = self.builder("to-fill")[1]
        self.builder("build")
        self.assertEqual(self.builder("to-fill")[1], before)

    def test_to_fill_lists_the_documents_to_read_for_one_variable(self) -> None:
        self.builder("build")
        _, listing = self.builder("to-fill", "--variable", "rito")
        self.assertTrue(listing)
        self.assertEqual({row["variable"] for row in listing}, {"rito"})
        self.assertTrue(all(row["source_document_id"] and row["source_title"] for row in listing))

    def test_record_then_show_gives_the_value_on_the_date_and_survives_a_rebuild(self) -> None:
        self.builder("build")
        _, listing = self.builder("to-fill", "--variable", "rito")
        target = listing[0]
        code, _ = self.builder("record", target["case_number"], "--variable", "rito", "--source-ref", target["source_ref"],
                               "--value", '{"rito": "ordinario"}', "--recorded-by", "revisor.exemplo")
        self.assertEqual(code, 0)

        self.builder("build")
        _, shown = self.builder("show", target["case_number"], "--as-of", AS_OF)

        rite = shown["variables"]["rito"]
        self.assertEqual((rite["filled_rows"], rite["to_fill_rows"]), (2, len(listing) - 1))
        self.assertEqual(shown["variables"]["classe_processual"]["current"], {"classe": "AC"})
        self.assertNotIn(target["source_ref"], [r["source_ref"] for r in self.builder("to-fill", "--variable", "rito")[1]])

    def test_record_for_a_missing_row_fails_with_an_error_message(self) -> None:
        self.builder("build")
        code, _ = self.builder("record", "08700.011814/2026-31", "--variable", "rito", "--source-ref", "protocol:nao-existe",
                               "--value", '{"rito": "x"}', "--recorded-by", "revisor.exemplo")
        self.assertEqual(code, 1)
        self.assertIn("Não há linha", self.last_error)

    def test_the_core_schema_version_is_untouched_and_tables_are_owned_by_this_package(self) -> None:
        self.builder("build")
        with closing(sqlite3.connect(self.cli.database_path)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE name LIKE 'case_timeline_%'")}
        self.assertEqual(tables, {"case_timeline_meta", "case_timeline_builds", "case_timeline_entries", "case_timeline_recorded_values",
                                  "case_timeline_observations", "case_timeline_participations", "case_timeline_documents", "case_timeline_parties",
                                  "case_timeline_entities", "case_timeline_observation_candidates", "case_timeline_events", "case_timeline_party_roles", "case_timeline_case_summary", "case_timeline_cnae_sections", "case_timeline_legal_deadlines", "case_timeline_state_intervals", "case_timeline_party_companies", "case_timeline_case_citations", "case_timeline_topic_passages", "case_timeline_citation_mentions", "case_timeline_checks",
                                  "case_timeline_case_inputs", "case_timeline_participation_candidates", "case_timeline_document_signatures"})

    def write_dictionary(self, name: str, content: str) -> None:
        folder = self.cli.root / "dict"
        folder.mkdir(exist_ok=True)
        (folder / name).write_text(content, encoding="utf-8")

    def test_a_mistake_in_a_dictionary_stops_the_build_naming_file_and_line(self) -> None:
        self.write_dictionary("escritorios_de_direito.csv", "nome;apelidos;dominios;pessoas\nAbc;;abc@x.com;\n")
        code, _ = self.builder("build")
        self.assertEqual(code, 1)
        self.assertIn("escritorios_de_direito.csv, linha 2", self.last_error)

    def test_dictionaries_command_reports_what_was_loaded(self) -> None:
        self.write_dictionary("consultorias_economicas.csv", "nome;apelidos;dominios;pessoas\nLCA Consultores;LCA;lca.com.br;Maria da Silva Souza\n")
        code, loaded = self.builder("dictionaries")
        self.assertEqual((code, loaded["entidades"], loaded["pessoas"]), (0, 1, 1))

    def test_an_entity_named_in_a_movement_is_listed_with_the_movement_that_proves_it(self) -> None:
        self.builder("build")
        movement = self.database().execute("SELECT description FROM case_movements WHERE description LIKE '%@%' LIMIT 1").fetchone()
        domain = movement[0].split("@", 1)[1].split(")")[0].split()[0].rstrip(".,;") if movement else ""
        if not domain:
            self.skipTest("o processo de teste não tem andamento com e-mail")
        self.write_dictionary("escritorios_de_direito.csv", f"nome;apelidos;dominios;pessoas\nEscritório XYZ;XYZ;{domain};\n")
        self.builder("build")
        _, found = self.builder("participations", "--entity", "xyz")
        self.assertTrue(found)
        self.assertEqual({row["entity_name"] for row in found}, {"Escritório XYZ"})
        self.assertTrue(all(row["movement_ref"] and row["matched_text"] == "@" + domain for row in found if row["matched_by"] == "dominio"))

    def test_observations_can_be_listed_by_kind_and_by_missing_owner(self) -> None:
        self.builder("build")
        _, everything = self.builder("observations")
        _, orphans = self.builder("observations", "--unattributed")
        self.assertTrue(all(row["subject"] == "" for row in orphans))
        self.assertLessEqual(len(orphans), len(everything))


if __name__ == "__main__":
    unittest.main()
