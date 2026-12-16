import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from cade_case_store.database import initialize_schema, open_database
from case_timeline_builder.storage.entry_storage import start_build
from case_timeline_builder.storage.timeline_tables import ensure_timeline_tables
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


if __name__ == "__main__":
    unittest.main()
