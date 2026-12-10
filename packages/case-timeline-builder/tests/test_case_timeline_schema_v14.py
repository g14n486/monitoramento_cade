import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from cade_case_store.database import initialize_schema, open_database
from case_timeline_builder.analysis.case_analysis import analyze_case
from case_timeline_builder.domain.dictionaries import Dictionaries
from case_timeline_builder.storage.extraction_storage import replace_case_results
from case_timeline_builder.storage.timeline_tables import TIMELINE_SCHEMA_VERSION, ensure_timeline_tables
from case_timeline_extraction_helpers import AC_ORDINARIO_LABEL, case_with


def stored_certificate_case() -> sqlite3.Connection:
    """An AC whose certificate of final judgment names the case itself, built and stored."""
    own_number = case_with((("Certidão", "2026-07-20"),))[0].formatted_number
    text = f"nesta data transcorreu em branco o prazo cabível, transitando em julgado o Ato de Concentração nº {own_number}."
    case, read_text = case_with((("Certidão", "2026-07-20"),), [[text]], type_label=AC_ORDINARIO_LABEL)
    connection = sqlite3.connect(":memory:")
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("CREATE TABLE cases (case_id INTEGER PRIMARY KEY, formatted_number TEXT, normalized_number TEXT)")
    connection.execute("INSERT INTO cases VALUES (?, ?, ?)", (case.case_id, case.formatted_number, case.normalized_number))
    ensure_timeline_tables(connection)
    connection.execute("INSERT INTO case_timeline_builds (build_id, started_at, logic_hash, logic_version) VALUES ('b', 'now', 'h', '1')")
    replace_case_results(connection, "b", case.case_id, analyze_case(case, Dictionaries(), read_text))
    return connection


class StoredContextCheckTests(unittest.TestCase):
    def test_a_check_is_stored_against_the_key_its_event_is_stored_with(self) -> None:
        with closing(stored_certificate_case()) as connection:
            rows = connection.execute("SELECT e.event_type, k.check_id, k.result FROM case_timeline_checks k"
                                      " JOIN case_timeline_events e ON e.case_id = k.case_id AND e.event_key = k.item_key").fetchall()
        self.assertEqual(rows, [("transito_em_julgado", "contexto.processo_no_trecho", "apoia")])

    def test_the_items_to_confirm_are_what_a_text_rule_or_a_cnae_owner_says_never_a_title(self) -> None:
        with closing(stored_certificate_case()) as connection:
            rows = connection.execute("SELECT item_kind, item_type, value FROM v_case_timeline_checkable_items").fetchall()
        self.assertEqual(rows, [("evento", "transito_em_julgado", "")])

    def test_every_stored_check_points_at_an_item_the_next_stage_confirms(self) -> None:
        """The Python checks and the SQL view name the same items: a check on anything else would be a flag no one can resolve."""
        with closing(stored_certificate_case()) as connection:
            orphans = connection.execute("SELECT item_key FROM case_timeline_checks k WHERE NOT EXISTS (SELECT 1 FROM v_case_timeline_checkable_items i"
                                         " WHERE i.case_id = k.case_id AND i.item_key = k.item_key)").fetchall()
            checks = connection.execute("SELECT COUNT(*) FROM case_timeline_checks").fetchone()[0]
        self.assertEqual((orphans, checks), ([], 1))

    def test_every_event_has_its_key(self) -> None:
        with closing(stored_certificate_case()) as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM case_timeline_events WHERE event_key = ''").fetchone()[0], 0)

    def test_a_rebuild_replaces_the_checks_of_the_case(self) -> None:
        with closing(stored_certificate_case()) as connection:
            case, read_text = case_with((("Certidão", "2026-07-20"),), [["nada a certificar"]], type_label=AC_ORDINARIO_LABEL)
            replace_case_results(connection, "b", case.case_id, analyze_case(case, Dictionaries(), read_text))
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM case_timeline_checks").fetchone()[0], 0)


class SchemaVersion14Tests(unittest.TestCase):
    def test_a_version_13_base_gains_the_item_keys_and_the_checks_table(self) -> None:
        with tempfile.TemporaryDirectory() as directory, closing(open_database(Path(directory) / "cade.sqlite3")) as connection:
            initialize_schema(connection)
            ensure_timeline_tables(connection)
            for (view,) in connection.execute("SELECT name FROM sqlite_master WHERE type = 'view'").fetchall():
                connection.execute(f'DROP VIEW "{view}"')
            connection.execute("DROP TABLE case_timeline_checks")
            connection.execute("DROP INDEX idx_case_timeline_events_key")
            connection.execute("DROP INDEX idx_case_timeline_observations_key")
            connection.execute("ALTER TABLE case_timeline_events DROP COLUMN event_key")
            connection.execute("ALTER TABLE case_timeline_observations DROP COLUMN observation_key")
            connection.execute("UPDATE case_timeline_meta SET value = '13' WHERE key = 'schema_version'")
            ensure_timeline_tables(connection)
            event_columns = {r[1] for r in connection.execute("PRAGMA table_info(case_timeline_events)")}
            observation_columns = {r[1] for r in connection.execute("PRAGMA table_info(case_timeline_observations)")}
            tables = {r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            version = connection.execute("SELECT value FROM case_timeline_meta WHERE key = 'schema_version'").fetchone()[0]
        self.assertEqual(TIMELINE_SCHEMA_VERSION, 14)
        self.assertEqual(("event_key" in event_columns, "observation_key" in observation_columns, "case_timeline_checks" in tables, version),
                         (True, True, True, "14"))


if __name__ == "__main__":
    unittest.main()
