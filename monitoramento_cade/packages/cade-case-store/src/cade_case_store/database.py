"""SQLite connection management, unit-of-work transactions, and OS writer lock."""

import fcntl
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from cade_case_store.errors import DatabaseLockError, DatabaseSchemaError
from cade_case_store.schema import SCHEMA_DDL, SCHEMA_VERSION


def open_database(db_path: Path) -> sqlite3.Connection:
    """Open a WAL-mode SQLite connection with foreign keys enabled."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path, timeout=30.0)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    connection.execute("PRAGMA synchronous = NORMAL")
    return connection


def initialize_schema(connection: sqlite3.Connection) -> None:
    """Create the schema in a new database; refuse a database from another schema version."""
    current_version = connection.execute("PRAGMA user_version").fetchone()[0]
    has_tables = connection.execute("SELECT 1 FROM sqlite_schema WHERE type = 'table' AND name = 'cases'").fetchone()
    if current_version == 0 and has_tables:
        current_version = "desconhecida (tabelas sem versão)"
    if current_version not in (0, SCHEMA_VERSION):
        raise DatabaseSchemaError(
            f"Base com versão de esquema {current_version}; esperado {SCHEMA_VERSION}. "
            "Arquive a base antiga e recoleste, ou migre-a explicitamente."
        )
    connection.executescript(SCHEMA_DDL)
    connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


@contextmanager
def database_transaction(connection: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Execute a short atomic write transaction."""
    with connection:
        yield connection


def optimize_database(connection: sqlite3.Connection) -> None:
    """Refresh the query planner's statistics where they are missing or stale (0x10002: also tables never analyzed). Changes no data."""
    connection.execute("PRAGMA optimize=0x10002")


def checkpoint_database(connection: sqlite3.Connection) -> None:
    """Flush the WAL journal cleanly into the main database file."""
    connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")


@contextmanager
def acquire_database_lock(lock_path: Path) -> Iterator[None]:
    """Acquire a non-blocking OS advisory lock to prevent concurrent writers."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a+", encoding="utf-8") as handle:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise DatabaseLockError("Outra coleta mantém a trava de escrita da base.") from exc
        yield
