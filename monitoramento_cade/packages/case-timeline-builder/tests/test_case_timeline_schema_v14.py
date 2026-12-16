import sqlite3
import unittest
from contextlib import closing

from case_timeline_builder.analysis.case_analysis import analyze_case
from case_timeline_builder.domain.dictionaries import Dictionaries
from case_timeline_builder.storage.extraction_storage import replace_case_results
from case_timeline_builder.storage.timeline_tables import ensure_timeline_tables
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


if __name__ == "__main__":
    unittest.main()
