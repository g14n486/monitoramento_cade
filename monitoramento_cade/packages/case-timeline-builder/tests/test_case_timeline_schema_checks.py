import sqlite3
import unittest

from case_timeline_builder.domain.case_profiles import CLASS_TO_PROFILE
from case_timeline_builder.domain.event_vocabulary import CLOSING_BASES, RITES
from case_timeline_builder.storage.timeline_tables import TIMELINE_SCHEMA_VERSION, ensure_timeline_tables

COLUMNS = ("case_id, case_class, rite, class_change_count, rite_change_count, opened_on, closing_basis, protocol_count, movement_count, meeting_document_count,"
           " dee_involved, economic_advisor_count, law_firm_count, interested_party_count, state_as_of")


def a_database() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.execute("PRAGMA foreign_keys = OFF")
    connection.execute("CREATE TABLE cases (case_id INTEGER PRIMARY KEY, formatted_number TEXT, normalized_number TEXT, public_url TEXT)")
    ensure_timeline_tables(connection)
    return connection


def insert_summary(connection: sqlite3.Connection, case_id: int, case_class=None, rite=None, closing_basis=None) -> None:
    connection.execute(f"INSERT INTO case_timeline_case_summary ({COLUMNS}) VALUES (?, ?, ?, 0, 0, '2024-01-01', ?, 0, 0, 0, 0, 0, 0, 0, '2026-12-10')",
                       (case_id, case_class, rite, closing_basis))


class ClosedValueChecksTests(unittest.TestCase):
    def test_every_value_of_the_vocabulary_is_accepted(self) -> None:
        connection = a_database()
        values = [*((c, None, None) for c in CLASS_TO_PROFILE), *((None, r, None) for r in RITES), *((None, None, b) for b in CLOSING_BASES)]
        for case_id, (case_class, rite, basis) in enumerate(values, start=1):
            insert_summary(connection, case_id, case_class, rite, basis)

    def test_a_value_outside_the_vocabulary_is_refused_by_the_database_itself(self) -> None:
        connection = a_database()
        for column, value in (("case_class", "XX"), ("rite", "rapido"), ("closing_basis", "desistencia")):
            with self.subTest(column=column), self.assertRaises(sqlite3.IntegrityError):
                insert_summary(connection, 99, **{column: value})

    def test_unknown_stays_null_and_is_accepted(self) -> None:
        insert_summary(a_database(), 1)


class StateIntervalQueryTests(unittest.TestCase):
    def test_cases_in_a_rite_on_a_day_use_the_interval_index_and_not_a_table_scan(self) -> None:
        plan = " ".join(row[3] for row in a_database().execute(
            "EXPLAIN QUERY PLAN SELECT COUNT(DISTINCT case_id) FROM case_timeline_state_intervals"
            " WHERE attribute = 'rito' AND value = 'sumario' AND valid_from <= '2024-01-01' AND (valid_to IS NULL OR '2024-01-01' < valid_to)"))
        self.assertIn("idx_case_timeline_state_intervals_lookup", plan)

    def test_an_interval_that_ends_before_it_starts_is_refused(self) -> None:
        connection = a_database()
        with self.assertRaises(sqlite3.IntegrityError):
            connection.execute("INSERT INTO case_timeline_state_intervals VALUES (1, 'rito', 'sumario', '2024-02-01', '2024-01-01', 'rito_adotado', '1')")


class UpgradeFromVersionEightTests(unittest.TestCase):
    def test_an_older_summary_table_without_the_checks_is_replaced_and_the_version_moves_on(self) -> None:
        connection = sqlite3.connect(":memory:")
        connection.execute("CREATE TABLE case_timeline_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) STRICT")
        connection.execute("INSERT INTO case_timeline_meta VALUES ('schema_version', '8')")
        connection.execute("CREATE TABLE case_timeline_case_summary (case_id INTEGER PRIMARY KEY, rite TEXT) STRICT")
        connection.execute("CREATE TABLE cases (case_id INTEGER PRIMARY KEY, formatted_number TEXT, normalized_number TEXT, public_url TEXT)")
        ensure_timeline_tables(connection)
        self.assertEqual(connection.execute("SELECT value FROM case_timeline_meta WHERE key = 'schema_version'").fetchone()[0], str(TIMELINE_SCHEMA_VERSION))
        with self.assertRaises(sqlite3.IntegrityError):
            insert_summary(connection, 1, rite="rapido")


if __name__ == "__main__":
    unittest.main()


# Foreign keys whose parent row is never deleted by a build, or whose column is already the rowid: no index needed.
_FOREIGN_KEYS_WITHOUT_INDEX = {("case_timeline_entries", ("build_id",)), ("case_timeline_case_summary", ("case_id",)),
                               ("case_timeline_case_inputs", ("case_id",))}  # case_id is the primary key: already indexed


class ForeignKeyIndexTests(unittest.TestCase):
    def test_every_foreign_key_a_rebuild_deletes_through_is_indexed(self) -> None:
        """A build deletes the documents and parties of a case; without an index on the child's key, SQLite scans the whole
        child table once per deleted parent row, so a rebuild slows down with the size of the base, not of the case."""
        connection = a_database()
        tables = [r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name LIKE 'case_timeline_%'")]
        missing = []
        for table in tables:
            keys: dict[int, list[str]] = {}
            for key_id, _, _, column, *_ in connection.execute(f"PRAGMA foreign_key_list('{table}')"):
                keys.setdefault(key_id, []).append(column)
            indexes = [[r[2] for r in connection.execute(f"PRAGMA index_info('{i[1]}')")] for i in connection.execute(f"PRAGMA index_list('{table}')")]
            for columns in keys.values():
                covered = any(sorted(index[:len(columns)]) == sorted(columns) for index in indexes)
                if not covered and (table, tuple(columns)) not in _FOREIGN_KEYS_WITHOUT_INDEX:
                    missing.append(f"{table}({', '.join(columns)})")
        self.assertEqual(missing, [])


class DashboardViewsTests(unittest.TestCase):
    """The dashboard reads the consolidated base (case-consolidation publish); the processing base keeps no view for it."""

    def test_the_views_once_made_for_the_dashboard_are_dropped_from_an_existing_base(self) -> None:
        connection = a_database()
        connection.execute("CREATE VIEW v_dash_case_header AS SELECT 1 AS x")
        ensure_timeline_tables(connection)
        views = [row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'view' AND name LIKE 'v_dash_%'")]
        self.assertEqual(views, [])
