import sqlite3
import unittest

from cade_case_store.errors import DatabaseSchemaError
from case_timeline_builder.domain.case_profiles import CLASS_TO_PROFILE
from case_timeline_builder.domain.event_vocabulary import CLOSING_BASES, RITES
from case_timeline_builder.storage.timeline_tables import ensure_timeline_tables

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


class UnreadObjectsTests(unittest.TestCase):
    """What no stage, page or command read is not built: the state intervals and two views written for a dashboard over this base."""

    UNREAD = ("case_timeline_state_intervals", "v_case_timeline_economic_advice", "v_case_timeline_participants")

    def names(self, connection: sqlite3.Connection) -> set[str]:
        return {name for (name,) in connection.execute("SELECT name FROM sqlite_master")}

    def test_a_new_base_does_not_have_them(self) -> None:
        self.assertEqual(self.names(a_database()) & set(self.UNREAD), set())

    def test_a_base_that_still_has_them_loses_them_and_keeps_its_version(self) -> None:
        connection = a_database()
        connection.executescript("CREATE TABLE case_timeline_state_intervals (case_id INTEGER);"
                                 "CREATE VIEW v_case_timeline_economic_advice AS SELECT 1; CREATE VIEW v_case_timeline_participants AS SELECT 1;")
        ensure_timeline_tables(connection)
        self.assertEqual(self.names(connection) & set(self.UNREAD), set())
        self.assertEqual(connection.execute("SELECT value FROM case_timeline_meta WHERE key = 'schema_version'").fetchone()[0], "16")


class OlderBaseTests(unittest.TestCase):
    def test_a_base_of_an_older_version_is_refused_before_any_table_is_created(self) -> None:
        connection = sqlite3.connect(":memory:")
        connection.execute("CREATE TABLE case_timeline_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) STRICT")
        connection.execute("INSERT INTO case_timeline_meta VALUES ('schema_version', '15')")
        with self.assertRaisesRegex(DatabaseSchemaError, "653ba80"):
            ensure_timeline_tables(connection)
        self.assertEqual([r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type IN ('table', 'view')")], ["case_timeline_meta"])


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

