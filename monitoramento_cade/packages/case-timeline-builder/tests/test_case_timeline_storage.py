import tempfile
import unittest
from pathlib import Path

from cade_case_store.case_repository import CaseRepository
from cade_case_store.database import initialize_schema, open_database
from cade_case_store.models import DiscoveredCase
from case_timeline_builder.domain.current_values import current_values_as_of
from case_timeline_builder.entries.entry_builder import build_timeline_entries
from case_timeline_builder.storage.entry_storage import list_rows, record_value, replace_case_entries, start_build
from case_timeline_builder.domain.timeline_entry import FILLED, TO_FILL
from case_timeline_builder.storage.timeline_tables import ensure_timeline_tables
from case_timeline_fixtures import AC_ORDINARIO_LABEL, COLLECTED_AFTER_CONVERSION, INQUERITO_LABEL, synthetic_case

NUMBER = "08700000001202600"


class TimelineStorageTestCase(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.connection = open_database(Path(directory.name) / "cade.sqlite3")
        self.addCleanup(self.connection.close)
        initialize_schema(self.connection)
        ensure_timeline_tables(self.connection)
        CaseRepository(self.connection).upsert_discovered_cases([DiscoveredCase(NUMBER, "08700.000001/2026-00", "")])
        self.case_id = self.connection.execute("SELECT case_id FROM cases").fetchone()[0]
        self.builds = 0

    def build(self, case) -> None:
        """What a build does for one case: derive the rows and replace the stored ones."""
        self.builds += 1
        build_id = f"build-{self.builds}"
        start_build(self.connection, build_id, "hash", "1")
        replace_case_entries(self.connection, build_id, self.case_id, build_timeline_entries(case).entries)

    def rows(self, **filters):
        return list_rows(self.connection, normalized_number=NUMBER, **filters)


class RebuildKeepsRecordedValuesTests(TimelineStorageTestCase):
    def test_a_value_recorded_from_a_document_survives_rebuilding_the_table(self) -> None:
        case = synthetic_case(titles=(("Procuração", "2026-05-01"),))
        self.build(case)
        record_value(self.connection, NUMBER, "advogados_e_escritorios", "protocol:1000", {"outorgante": "Empresa Exemplo S.A."}, "revisor.exemplo")

        self.build(case)

        (row,) = self.rows(variable="advogados_e_escritorios")
        self.assertEqual((row["status"], row["value"], row["filled_by"]), (FILLED, {"outorgante": "Empresa Exemplo S.A."}, "revisor.exemplo"))

    def test_a_recorded_value_can_be_corrected_and_the_row_stops_being_listed_as_to_fill(self) -> None:
        self.build(synthetic_case(titles=(("Procuração", "2026-05-01"),)))
        self.assertEqual(len(self.rows(status=TO_FILL)), 1)
        for outorgante in ("Errada", "Empresa Exemplo S.A."):
            record_value(self.connection, NUMBER, "advogados_e_escritorios", "protocol:1000", {"outorgante": outorgante}, "revisor.exemplo")
        self.assertEqual(self.rows(status=TO_FILL), [])
        self.assertEqual(self.rows(status=FILLED)[0]["value"], {"outorgante": "Empresa Exemplo S.A."})

    def test_recording_for_a_row_that_does_not_exist_is_refused(self) -> None:
        self.build(synthetic_case(titles=(("Procuração", "2026-05-01"),)))
        with self.assertRaisesRegex(ValueError, "Não há linha"):
            record_value(self.connection, NUMBER, "advogados_e_escritorios", "protocol:9999", {"x": "y"}, "revisor.exemplo")
        with self.assertRaisesRegex(ValueError, "Variável desconhecida"):
            record_value(self.connection, NUMBER, "inexistente", "protocol:1000", {"x": "y"}, "revisor.exemplo")
        with self.assertRaisesRegex(ValueError, "quem o registrou"):
            record_value(self.connection, NUMBER, "advogados_e_escritorios", "protocol:1000", {"x": "y"}, " ")

    def test_rows_of_documents_that_left_the_case_disappear_on_rebuild(self) -> None:
        self.build(synthetic_case(titles=(("Procuração", "2026-05-01"), ("Substabelecimento", "2026-05-02"))))
        self.build(synthetic_case(titles=(("Procuração", "2026-05-01"),)))
        self.assertEqual([r["source_ref"] for r in self.rows(variable="advogados_e_escritorios")], ["protocol:1000"])


class FilteringDocumentsToFillTests(TimelineStorageTestCase):
    def test_representadas_of_a_conduct_case_are_read_from_the_instauration_despacho(self) -> None:
        self.build(synthetic_case(type_label=INQUERITO_LABEL, titles=(("Despacho SG Instauração IA", "2026-05-02"), ("Procuração", "2026-05-03"))))
        rows = self.rows(variable="representadas", document_kind="despacho_instauracao", status=TO_FILL)
        self.assertEqual([(r["source_title"], r["source_document_id"], r["effective_date"]) for r in rows], [("Despacho SG Instauração IA", "1000", "2026-05-02")])

    def test_filtering_by_document_kind_alone_lists_every_variable_that_reads_it(self) -> None:
        self.build(synthetic_case(titles=(("Despacho SG 840", "2026-05-02"),)))
        self.assertEqual({r["variable"] for r in self.rows(document_kind="despacho_sg")}, {"rito", "complexidade"})

    def test_an_unknown_status_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "Situação desconhecida"):
            self.rows(status="pendente")

    def test_a_row_carries_where_to_find_the_document(self) -> None:
        self.build(synthetic_case(titles=(("Despacho SG 840", "2026-05-02"),)))
        (row, *_) = self.rows(variable="rito", document_kind="despacho_sg")
        self.assertEqual((row["source_ref"], row["public_url"], row["local_file"]), ("protocol:1000", "", ""))


class RiteHistoryTests(TimelineStorageTestCase):
    def rite_on(self, day: str) -> dict[str, str] | None:
        return current_values_as_of(self.rows(variable="rito"), day)["rito"]["current"]

    def test_a_summary_case_that_became_ordinary_shows_each_rite_on_its_date(self) -> None:
        case = synthetic_case(type_label=AC_ORDINARIO_LABEL, titles=(("Edital 1", "2026-05-02"), ("Despacho SG Conversão de Rito", "2026-06-01")),
                              collected_at=COLLECTED_AFTER_CONVERSION)
        self.build(case)
        record_value(self.connection, NUMBER, "rito", "protocol:1000", {"rito": "sumario"}, "revisor.exemplo")
        record_value(self.connection, NUMBER, "rito", "protocol:1001", {"rito": "ordinario"}, "revisor.exemplo")

        self.assertEqual(self.rite_on("2026-05-15"), {"rito": "sumario"})
        self.assertEqual(self.rite_on("2026-06-15"), {"rito": "ordinario"})
        self.assertIsNone(self.rite_on("2026-04-01"))

    def test_a_cancelled_document_never_becomes_the_current_value(self) -> None:
        case = synthetic_case(titles=(("Despacho SG Conversão de Rito", "2026-06-01"),),
                              movements=(("Cancelado documento 1000 (Despacho SG Conversão de Rito). Erro", "2026-06-02T10:00:00"),))
        self.build(case)
        record_value(self.connection, NUMBER, "rito", "protocol:1000", {"rito": "ordinario"}, "revisor.exemplo")
        summary = current_values_as_of(self.rows(variable="rito"), "2026-12-01")["rito"]
        self.assertEqual((summary["current"], summary["filled_rows"]), ({"rito": "ordinario"}, 2))
        self.assertNotEqual(summary["source_ref"], "protocol:1000")


if __name__ == "__main__":
    unittest.main()
