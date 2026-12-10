"""Reading and writing the timeline tables: replace derived rows per case, record values, list rows."""

import json
import sqlite3
from datetime import datetime, timezone

from cade_case_store.database import database_transaction
from case_timeline_builder.domain.timeline_entry import FILLED, TO_FILL, TimelineEntry
from case_timeline_builder.domain.variables import VARIABLES_BY_KEY
from run_toolkit.code_version import UNKNOWN_CODE_VERSION, CodeVersion

_ENTRY_COLUMNS = ("variable", "source_ref", "status", "value_json", "effective_date", "date_basis", "source_kind", "source_document_id",
                  "source_title", "document_kind", "trigger_id", "trigger_status", "matched_text", "filled_by", "invalidated_by", "invalidated_at")


def start_build(connection: sqlite3.Connection, build_id: str, logic_hash: str, logic_version: str, dictionaries_hash: str = "",
                code: CodeVersion = UNKNOWN_CODE_VERSION) -> None:
    with database_transaction(connection):
        connection.execute("INSERT INTO case_timeline_builds (build_id, started_at, logic_hash, logic_version, dictionaries_hash, git_commit, code_modified)"
                           " VALUES (?, ?, ?, ?, ?, ?, ?)",
                           (build_id, _now(), logic_hash, logic_version, dictionaries_hash, code.git_commit, int(code.modified)))


def finish_build(connection: sqlite3.Connection, build_id: str, cases_built: int, cases_skipped: int) -> None:
    with database_transaction(connection):
        connection.execute("UPDATE case_timeline_builds SET finished_at = ?, cases_built = ?, cases_skipped = ? WHERE build_id = ?",
                           (_now(), cases_built, cases_skipped, build_id))


def replace_case_entries(connection: sqlite3.Connection, build_id: str, case_id: int, entries: tuple[TimelineEntry, ...]) -> None:
    """Swap the derived rows of one case in one transaction. Recorded values are not touched."""
    with database_transaction(connection):
        write_case_entries(connection, build_id, case_id, entries)


def write_case_entries(connection: sqlite3.Connection, build_id: str, case_id: int, entries: tuple[TimelineEntry, ...]) -> None:
    placeholders = ", ".join("?" * (len(_ENTRY_COLUMNS) + 2))
    connection.execute("DELETE FROM case_timeline_entries WHERE case_id = ?", (case_id,))
    connection.executemany(
        f"INSERT INTO case_timeline_entries (case_id, build_id, {', '.join(_ENTRY_COLUMNS)}) VALUES ({placeholders})",
        [(case_id, build_id, e.variable, e.source_ref, e.status, _dump(e.value) if e.value is not None else None, e.effective_date, e.date_basis,
          e.source_kind, e.source_document_id, e.source_title, e.document_kind, e.trigger_id, e.trigger_status, e.matched_text,
          e.filled_by, e.invalidated_by, e.invalidated_at) for e in entries],
    )


def record_value(connection: sqlite3.Connection, normalized_number: str, variable: str, source_ref: str, value: dict[str, object], recorded_by: str) -> None:
    """Record the value read from a source document. Fails when the row does not exist, so a typo cannot create a ghost value."""
    if variable not in VARIABLES_BY_KEY:
        raise ValueError(f"Variável desconhecida: {variable}")
    if not value or not recorded_by.strip():
        raise ValueError("Informe o valor (não vazio) e quem o registrou.")
    row = connection.execute(
        "SELECT e.case_id FROM case_timeline_entries e JOIN cases c USING (case_id) WHERE c.normalized_number = ? AND e.variable = ? AND e.source_ref = ?",
        (normalized_number, variable, source_ref)).fetchone()
    if row is None:
        raise ValueError(f"Não há linha para {variable} / {source_ref} no processo {normalized_number}; rode 'build' e confira com 'to-fill'.")
    with database_transaction(connection):
        connection.execute(
            "INSERT INTO case_timeline_recorded_values (case_id, variable, source_ref, value_json, recorded_by, recorded_at) VALUES (?,?,?,?,?,?)"
            " ON CONFLICT (case_id, variable, source_ref) DO UPDATE SET value_json = excluded.value_json, recorded_by = excluded.recorded_by,"
            " recorded_at = excluded.recorded_at",
            (row[0], variable, source_ref, _dump(value), recorded_by.strip(), _now()))


def list_rows(connection: sqlite3.Connection, *, normalized_number: str = "", variable: str = "", document_kind: str = "",
              status: str = "") -> list[dict[str, object]]:
    """Rows with the recorded value joined on. A row with a recorded value counts as filled, whatever the build said."""
    conditions, parameters = _filters(normalized_number, variable, document_kind, status)
    rows = connection.execute(_LIST_SQL + (" WHERE " + " AND ".join(conditions) if conditions else "") + " ORDER BY c.normalized_number, e.variable, e.effective_date, e.source_ref",
                              parameters).fetchall()
    return [_row_to_dict(row) for row in rows]


_LIST_SQL = """
SELECT c.formatted_number, e.*, r.value_json AS recorded_json, r.recorded_by, r.recorded_at,
       p.public_url, p.current_file_path, p.access_status
FROM case_timeline_entries e
JOIN cases c USING (case_id)
LEFT JOIN case_timeline_recorded_values r ON r.case_id = e.case_id AND r.variable = e.variable AND r.source_ref = e.source_ref
LEFT JOIN case_protocols p ON p.case_id = e.case_id AND e.source_ref = 'protocol:' || p.protocol_number
"""


def _filters(normalized_number: str, variable: str, document_kind: str, status: str) -> tuple[list[str], list[str]]:
    conditions, parameters = [], []
    for column, wanted in (("c.normalized_number", normalized_number), ("e.variable", variable), ("e.document_kind", document_kind)):
        if wanted:
            conditions.append(f"{column} = ?")
            parameters.append(wanted)
    if status == TO_FILL:
        conditions.append("e.status = 'to_fill' AND r.value_json IS NULL")
    elif status == FILLED:
        conditions.append("(e.status = 'filled' OR r.value_json IS NOT NULL)")
    elif status:
        raise ValueError(f"Situação desconhecida: {status} (use {FILLED} ou {TO_FILL})")
    return conditions, parameters


def _row_to_dict(row: sqlite3.Row) -> dict[str, object]:
    recorded = row["recorded_json"]
    value_json = recorded if recorded is not None else row["value_json"]
    return {
        "case_number": row["formatted_number"], "variable": row["variable"], "status": FILLED if value_json is not None else TO_FILL,
        "value": json.loads(value_json) if value_json is not None else None,
        "filled_by": row["recorded_by"] if recorded is not None else row["filled_by"], "recorded_at": row["recorded_at"] or "",
        "effective_date": row["effective_date"], "date_basis": row["date_basis"], "source_kind": row["source_kind"], "source_ref": row["source_ref"],
        "source_document_id": row["source_document_id"], "source_title": row["source_title"], "document_kind": row["document_kind"],
        "trigger_id": row["trigger_id"], "trigger_status": row["trigger_status"], "matched_text": row["matched_text"],
        "invalidated_by": row["invalidated_by"], "invalidated_at": row["invalidated_at"],
        "public_url": row["public_url"] or "", "local_file": row["current_file_path"] or "", "access_status": row["access_status"] or "",
    }


def _dump(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
