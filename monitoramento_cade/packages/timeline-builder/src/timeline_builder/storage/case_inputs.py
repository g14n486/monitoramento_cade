"""The mark of each case's last build (build_inputs.py): what it was built from and until when its rows hold."""

import sqlite3

CASE_INPUTS_DDL = """
CREATE TABLE IF NOT EXISTS case_timeline_case_inputs (
    case_id INTEGER PRIMARY KEY REFERENCES cases(case_id) ON DELETE CASCADE,
    build_id TEXT NOT NULL,
    input_hash TEXT NOT NULL,
    valid_until TEXT NOT NULL
) STRICT;
"""


def stored_case_inputs(connection: sqlite3.Connection) -> dict[int, tuple[str, str]]:
    return {case_id: (input_hash, until) for case_id, input_hash, until in
            connection.execute("SELECT case_id, input_hash, valid_until FROM case_timeline_case_inputs")}


def record_case_input(connection: sqlite3.Connection, case_id: int, build_id: str, input_hash: str, until: str) -> None:
    """Written after the case's rows, in its own transaction: a build that stops in between leaves no mark, so the case is built again."""
    with connection:
        connection.execute("INSERT INTO case_timeline_case_inputs VALUES (?, ?, ?, ?) ON CONFLICT (case_id) DO UPDATE SET"
                           " build_id = excluded.build_id, input_hash = excluded.input_hash, valid_until = excluded.valid_until",
                           (case_id, build_id, input_hash, until))
