import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from cade_case_store.database import initialize_schema, open_database
from case_timeline_builder.storage.entry_storage import start_build
from case_timeline_builder.storage.timeline_tables import TIMELINE_SCHEMA_VERSION, ensure_timeline_tables
from run_toolkit.code_version import CodeVersion


class BuildProvenanceStorageTests(unittest.TestCase):
    def test_a_build_records_the_commit_and_whether_the_code_was_modified(self) -> None:
        with tempfile.TemporaryDirectory() as directory, closing(open_database(Path(directory) / "cade.sqlite3")) as connection:
            initialize_schema(connection)
            ensure_timeline_tables(connection)
            start_build(connection, "b1", "hash", "1", code=CodeVersion("a" * 40, True))
            start_build(connection, "b2", "hash", "1")
            rows = connection.execute("SELECT build_id, git_commit, code_modified FROM case_timeline_builds ORDER BY build_id").fetchall()
        self.assertEqual([tuple(r) for r in rows], [("b1", "a" * 40, 1), ("b2", "", 0)])

    def test_a_version_11_base_gains_the_columns_and_keeps_its_builds(self) -> None:
        with tempfile.TemporaryDirectory() as directory, closing(open_database(Path(directory) / "cade.sqlite3")) as connection:
            initialize_schema(connection)
            ensure_timeline_tables(connection)
            start_build(connection, "antigo", "hash", "1")
            connection.execute("ALTER TABLE case_timeline_builds DROP COLUMN git_commit")
            connection.execute("ALTER TABLE case_timeline_builds DROP COLUMN code_modified")
            connection.execute("UPDATE case_timeline_meta SET value = '11' WHERE key = 'schema_version'")
            ensure_timeline_tables(connection)
            row = connection.execute("SELECT build_id, git_commit, code_modified FROM case_timeline_builds").fetchone()
            version = connection.execute("SELECT value FROM case_timeline_meta WHERE key = 'schema_version'").fetchone()[0]
        self.assertEqual((tuple(row), version), (("antigo", "", 0), str(TIMELINE_SCHEMA_VERSION)))


if __name__ == "__main__":
    unittest.main()
