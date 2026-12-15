import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from cade_case_store.database import acquire_database_lock, initialize_schema, open_database, optimize_database
from cade_case_store.errors import DatabaseLockError, DatabaseSchemaError
from cade_case_store.run_repository import RunRepository


class DatabaseTests(unittest.TestCase):
    def test_schema_uses_wal_foreign_keys_and_a_single_writer_lock(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with closing(open_database(root / "cade.sqlite3")) as connection:
                initialize_schema(connection)
                self.assertEqual(connection.execute("PRAGMA journal_mode").fetchone()[0].lower(), "wal")
                self.assertEqual(connection.execute("PRAGMA foreign_keys").fetchone()[0], 1)

            lock_path = root / ".cade.lock"
            with acquire_database_lock(lock_path):
                with self.assertRaises(DatabaseLockError), acquire_database_lock(lock_path):
                    pass

    def test_initialization_is_idempotent_and_refuses_a_foreign_schema_version(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with closing(open_database(Path(directory) / "cade.sqlite3")) as connection:
                initialize_schema(connection)
                initialize_schema(connection)
                connection.execute("PRAGMA user_version = 99")
                with self.assertRaises(DatabaseSchemaError):
                    initialize_schema(connection)


    def test_unversioned_database_with_existing_tables_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with closing(open_database(Path(directory) / "cade.sqlite3")) as connection:
                connection.execute("CREATE TABLE cases (case_id INTEGER PRIMARY KEY)")
                with self.assertRaises(DatabaseSchemaError):
                    initialize_schema(connection)


class RunRepositoryTests(unittest.TestCase):
    def test_run_tracks_resume_errors_checkpoints_and_source_controls(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with closing(open_database(Path(directory) / "cade.sqlite3")) as connection:
                initialize_schema(connection)
                runs = RunRepository(connection)
                first = runs.resume_or_create_run("sei", "collect", '{"scope":"all"}', "run1", "/tmp/r1.log")
                self.assertEqual(first, "run1")
                runs.save_search_checkpoint(
                    run_id=first, window_key="100000512||", next_first_index=16,
                    next_url="https://sei.cade.gov.br/page2", expected_total=40, discovered_count=15, status="in_progress",
                )
                runs.record_error(first, "document", "123", "TimeoutError", "Read timed out")
                runs.finish_run(first, "completed_with_errors", {"documents_failed": 1})

                resumed = runs.resume_or_create_run("sei", "collect", '{"scope":"all"}', "run2", "/tmp/r2.log")
                self.assertEqual(resumed, first)
                self.assertEqual(runs.get_search_checkpoint(first, "100000512||").next_first_index, 16)

                runs.finish_run(first, "completed", {})
                self.assertEqual(runs.resume_or_create_run("sei", "collect", '{"scope":"all"}', "run3", "/tmp/r3.log"), "run3")

                runs.suspend_source("sei", "sei.cade.gov.br", "HTTP 403")
                self.assertEqual(runs.get_source_control("sei").suspended_reason, "HTTP 403")
                runs.resume_source("sei")
                self.assertEqual(runs.get_source_control("sei").suspended_reason, "")


class OptimizeTests(unittest.TestCase):
    def test_optimizing_gathers_the_planner_statistics_without_changing_rows(self) -> None:
        connection = sqlite3.connect(":memory:")
        connection.execute("CREATE TABLE t (a INTEGER)")
        connection.execute("CREATE INDEX t_a ON t (a)")
        connection.executemany("INSERT INTO t VALUES (?)", [(n,) for n in range(100)])
        optimize_database(connection)
        self.assertEqual(connection.execute("SELECT count(*) FROM t").fetchone()[0], 100)
        self.assertTrue(connection.execute("SELECT 1 FROM sqlite_master WHERE name = 'sqlite_stat1'").fetchone())


if __name__ == "__main__":
    unittest.main()
