"""Repository for collection runs, search checkpoints, errors, and source pacing."""

import sqlite3
from datetime import datetime, timezone

from cade_case_store.case_queries import discovered_case_from_row
from cade_case_store.database import database_transaction
from cade_case_store.models import DiscoveredCase, SearchCheckpoint, SourceControl


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class RunRepository:
    """Tracks run lifecycles, pagination checkpoints, errors, and source blocks."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._db = connection

    def resume_or_create_run(
        self,
        source_name: str,
        command_name: str,
        scope_key: str,
        new_run_id: str,
        log_path: str,
        *,
        revisit: bool = False,
    ) -> str:
        if not revisit:
            previous = self._db.execute(
                """
                SELECT run_id FROM collection_runs
                WHERE source_name = ? AND scope_key = ?
                  AND status IN ('running', 'completed_with_errors', 'paused_by_source')
                ORDER BY started_at DESC LIMIT 1
                """,
                (source_name, scope_key),
            ).fetchone()
            if previous is not None:
                run_id = str(previous[0])
                with database_transaction(self._db):
                    self._db.execute(
                        "UPDATE collection_runs SET status = 'running', log_path = ? WHERE run_id = ?",
                        (log_path, run_id),
                    )
                return run_id

        with database_transaction(self._db):
            self._db.execute(
                """
                INSERT INTO collection_runs (
                    run_id, source_name, command_name, scope_key, status, started_at, log_path
                ) VALUES (?, ?, ?, ?, 'running', ?, ?)
                """,
                (new_run_id, source_name, command_name, scope_key, _utc_now(), log_path),
            )
        return new_run_id

    def finish_run(self, run_id: str, status: str, counters: dict[str, int]) -> None:
        with database_transaction(self._db):
            self._db.execute(
                """
                UPDATE collection_runs
                SET status = ?,
                    finished_at = ?,
                    windows_succeeded = ?,
                    windows_failed = ?,
                    cases_discovered = ?,
                    case_pages_collected = ?,
                    case_pages_reused = ?,
                    case_pages_failed = ?,
                    documents_downloaded = ?,
                    documents_reused = ?,
                    documents_restricted = ?,
                    documents_failed = ?
                WHERE run_id = ?
                """,
                (
                    status,
                    _utc_now(),
                    counters.get("windows_succeeded", 0),
                    counters.get("windows_failed", 0),
                    counters.get("cases_discovered", 0),
                    counters.get("case_pages_collected", 0),
                    counters.get("case_pages_reused", 0),
                    counters.get("case_pages_failed", 0),
                    counters.get("documents_downloaded", 0),
                    counters.get("documents_reused", 0),
                    counters.get("documents_restricted", 0),
                    counters.get("documents_failed", 0),
                    run_id,
                ),
            )

    def record_error(
        self,
        run_id: str,
        stage: str,
        target: str,
        error_type: str,
        message: str,
        diagnostic_cache_path: str = "",
    ) -> None:
        with database_transaction(self._db):
            self._db.execute(
                """
                INSERT INTO collection_errors (
                    run_id, stage, target, error_type, message, diagnostic_cache_path, occurred_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (run_id, stage, target, error_type, message, diagnostic_cache_path, _utc_now()),
            )

    def find_settled_window(self, window_key: str, window_end: str, settled_days: int) -> str | None:
        """The latest run that finished this window ``settled_days`` or more after ``window_end`` (AAAA-MM-DD), or None."""
        row = self._db.execute(
            """
            SELECT run_id FROM search_checkpoints
            WHERE window_key = ? AND status IN ('completed', 'empty_confirmed') AND date(updated_at) >= date(?, ?)
            ORDER BY updated_at DESC LIMIT 1
            """,
            (window_key, window_end, f"+{settled_days} days"),
        ).fetchone()
        return str(row[0]) if row else None

    def get_search_checkpoint(self, run_id: str, window_key: str) -> SearchCheckpoint | None:
        row = self._db.execute(
            "SELECT * FROM search_checkpoints WHERE run_id = ? AND window_key = ?",
            (run_id, window_key),
        ).fetchone()
        if row is None:
            return None
        return SearchCheckpoint(
            run_id=str(row["run_id"]),
            window_key=str(row["window_key"]),
            next_first_index=int(row["next_first_index"]),
            next_url=str(row["next_url"]),
            expected_total=int(row["expected_total"]),
            discovered_count=int(row["discovered_count"]),
            status=str(row["status"]),
            last_error=str(row["last_error"]),
        )

    def save_search_checkpoint(
        self,
        *,
        run_id: str,
        window_key: str,
        next_first_index: int,
        next_url: str,
        expected_total: int,
        discovered_count: int,
        status: str,
        last_error: str = "",
    ) -> None:
        with database_transaction(self._db):
            self._db.execute(
                """
                INSERT OR REPLACE INTO search_checkpoints (
                    run_id, window_key, next_first_index, next_url,
                    expected_total, discovered_count, status, last_error, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    window_key,
                    next_first_index,
                    next_url,
                    expected_total,
                    discovered_count,
                    status,
                    last_error,
                    _utc_now(),
                ),
            )

    def get_source_control(self, source_name: str) -> SourceControl | None:
        row = self._db.execute("SELECT * FROM source_controls WHERE source_name = ?", (source_name,)).fetchone()
        if row is None:
            return None
        return SourceControl(
            source_name=str(row["source_name"]),
            host=str(row["host"]),
            next_allowed_epoch=float(row["next_allowed_epoch"]),
            suspended_reason=str(row["suspended_reason"]),
        )

    def set_source_delay(self, source_name: str, host: str, next_allowed_epoch: float) -> None:
        with database_transaction(self._db):
            self._db.execute(
                """
                INSERT INTO source_controls (source_name, host, next_allowed_epoch, suspended_reason, updated_at)
                VALUES (?, ?, ?, '', ?)
                ON CONFLICT(source_name) DO UPDATE SET
                    host = excluded.host,
                    next_allowed_epoch = excluded.next_allowed_epoch,
                    updated_at = excluded.updated_at
                """,
                (source_name, host, next_allowed_epoch, _utc_now()),
            )

    def suspend_source(self, source_name: str, host: str, reason: str) -> None:
        with database_transaction(self._db):
            self._db.execute(
                """
                INSERT INTO source_controls (source_name, host, next_allowed_epoch, suspended_reason, updated_at)
                VALUES (?, ?, 0, ?, ?)
                ON CONFLICT(source_name) DO UPDATE SET
                    host = excluded.host,
                    suspended_reason = excluded.suspended_reason,
                    updated_at = excluded.updated_at
                """,
                (source_name, host, reason, _utc_now()),
            )

    def resume_source(self, source_name: str) -> None:
        with database_transaction(self._db):
            self._db.execute(
                "UPDATE source_controls SET suspended_reason = '', next_allowed_epoch = 0, updated_at = ? WHERE source_name = ?",
                (_utc_now(), source_name),
            )

    def record_window_cases(self, run_id: str, window_key: str, normalized_numbers: list[str]) -> None:
        if not normalized_numbers:
            return
        with database_transaction(self._db):
            self._db.executemany(
                "INSERT OR IGNORE INTO run_window_cases (run_id, window_key, normalized_number) VALUES (?, ?, ?)",
                [(run_id, window_key, num) for num in normalized_numbers],
            )

    def list_window_cases(self, run_id: str, window_key: str) -> list[DiscoveredCase]:
        rows = self._db.execute(
            """
            SELECT c.* FROM run_window_cases rwc
            JOIN cases c ON c.normalized_number = rwc.normalized_number
            WHERE rwc.run_id = ? AND rwc.window_key = ?
            ORDER BY c.formatted_number
            """,
            (run_id, window_key),
        ).fetchall()
        return [discovered_case_from_row(row) for row in rows]
