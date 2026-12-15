"""The base opened for reading only, for the commands that measure or show and must never create or migrate a table."""

import sqlite3
from collections.abc import Sequence
from pathlib import Path


class ReadOnlyBaseError(ValueError):
    pass


def open_read_only(database: Path, tables_read: Sequence[str]) -> sqlite3.Connection:
    """The base as it is: a missing table is an error, never created here (the collector and the build create them)."""
    if not database.is_file():
        raise ReadOnlyBaseError(f"Base inexistente: {database}")
    connection = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    present = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    missing = [table for table in tables_read if table not in present]
    if missing:
        connection.close()
        raise ReadOnlyBaseError(f"A base não tem {', '.join(missing)}: rode a coleta e o build antes.")
    return connection
