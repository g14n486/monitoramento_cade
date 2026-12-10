"""Relational repository for cases, parties, protocols, files, movements, and external accesses.

Refreshing a case page upserts protocols and movements by their natural keys, so
``first_seen_at`` keeps recording when each document or movement first appeared.
"""

import sqlite3
from collections.abc import Callable
from datetime import datetime, timezone

from cade_case_store.case_queries import every_document_type, list_pending_cases, query_stored_cases
from cade_case_store.case_details_writer import (
    replace_attributes,
    replace_interested_parties,
    replace_related_cases,
    save_external_accesses,
    upsert_movements,
    upsert_protocols,
)
from cade_case_store.database import database_transaction
from cade_case_store.models import DiscoveredCase, ParsedCasePage, RelatedCaseRef, StoredCase


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class CaseRepository:
    """Single-responsibility store for case domain records in cade.sqlite3."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._db = connection

    def count_cases(self) -> int:
        return int(self._db.execute("SELECT COUNT(*) FROM cases").fetchone()[0])

    def upsert_discovered_cases(self, cases: list[DiscoveredCase]) -> int:
        """Register cases seen in a search listing without overwriting richer data."""
        if not cases:
            return 0
        now = _utc_now()
        rows = [
            (
                item.normalized_number, item.formatted_number, item.sei_type_code, item.sei_type_label,
                item.inclusion_date, item.unit, item.unit_name, item.public_url, item.search_url, now, now,
            )
            for item in cases
        ]
        with database_transaction(self._db):
            self._db.executemany(
                """
                INSERT INTO cases (
                    normalized_number, formatted_number, sei_type_code, sei_type_label,
                    inclusion_date, unit, unit_name, public_url, search_url, first_seen_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(normalized_number) DO UPDATE SET
                    sei_type_code = CASE WHEN excluded.sei_type_code <> '' THEN excluded.sei_type_code ELSE cases.sei_type_code END,
                    sei_type_label = CASE WHEN cases.is_case_page_collected = 1 THEN cases.sei_type_label
                                          WHEN excluded.sei_type_label <> '' THEN excluded.sei_type_label
                                          ELSE cases.sei_type_label END,
                    inclusion_date = CASE WHEN cases.inclusion_date <> '' THEN cases.inclusion_date ELSE excluded.inclusion_date END,
                    unit = CASE WHEN excluded.unit <> '' THEN excluded.unit ELSE cases.unit END,
                    unit_name = CASE WHEN excluded.unit_name <> '' THEN excluded.unit_name ELSE cases.unit_name END,
                    public_url = CASE WHEN excluded.public_url <> '' THEN excluded.public_url ELSE cases.public_url END,
                    search_url = CASE WHEN excluded.search_url <> '' THEN excluded.search_url ELSE cases.search_url END,
                    updated_at = excluded.updated_at
                """,
                rows,
            )
        return len(cases)

    def save_case_page(
        self,
        parsed: ParsedCasePage,
        case_page_sha256: str,
        case_page_cache_path: str,
        captured_at: float,
    ) -> int:
        """Persist everything read from one case page in a single transaction."""
        now = _utc_now()
        with database_transaction(self._db):
            case_id = self._upsert_case_row(parsed, case_page_sha256, case_page_cache_path, captured_at, now)
            replace_interested_parties(self._db, case_id, parsed.interested_parties)
            replace_attributes(self._db, case_id, parsed.attributes)
            replace_related_cases(self._db, case_id, parsed.related_cases)
            upsert_protocols(self._db, case_id, parsed.protocols, now)
            upsert_movements(self._db, case_id, parsed.movements, now)
            save_external_accesses(self._db, case_id, parsed.external_accesses)
        self._register_related_cases_for_discovery(parsed.related_cases)
        return case_id

    def record_protocol_file(
        self,
        normalized_number: str,
        sei_document_id: str,
        sha256: str,
        file_format: str,
        byte_size: int,
        relative_path: str,
        source_url: str,
    ) -> None:
        now = _utc_now()
        with database_transaction(self._db):
            case_id = self._case_id_for(normalized_number)
            self._db.execute(
                """
                INSERT OR IGNORE INTO protocol_files (
                    case_id, sei_document_id, sha256, file_format,
                    byte_size, relative_path, source_url, captured_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (case_id, sei_document_id, sha256, file_format, byte_size, relative_path, source_url, now),
            )
            self._db.execute(
                """
                UPDATE case_protocols
                SET current_file_sha256 = ?, current_file_path = ?, current_file_format = ?, downloaded_at = ?
                WHERE case_id = ? AND sei_document_id = ?
                """,
                (sha256, relative_path, file_format, now, case_id, sei_document_id),
            )

    def get_case(self, normalized_number: str) -> StoredCase | None:
        cases = self.query_cases(normalized_number=normalized_number)
        return cases[0] if cases else None

    def query_cases(self, **filters: str) -> list[StoredCase]:
        return query_stored_cases(self._db, **filters)

    def list_pending(
        self, *, download_documents: bool, case_type: str = "", wanted_document_type: Callable[[str], bool] = every_document_type,
    ) -> list[DiscoveredCase]:
        """Known cases whose page (or, when downloading, some public document of a wanted type) is still missing."""
        return list_pending_cases(
            self._db, download_documents=download_documents, case_type=case_type, wanted_document_type=wanted_document_type,
        )

    def _case_id_for(self, normalized_number: str) -> int:
        row = self._db.execute("SELECT case_id FROM cases WHERE normalized_number = ?", (normalized_number,)).fetchone()
        if row is None:
            raise KeyError(f"Processo ausente da base: {normalized_number}")
        return int(row[0])

    def _upsert_case_row(
        self, parsed: ParsedCasePage, sha256: str, cache_path: str, captured_at: float, now: str,
    ) -> int:
        self._db.execute(
            """
            INSERT INTO cases (
                normalized_number, formatted_number, sei_case_id, sei_type_label,
                specification, subjects, case_status, registration_date,
                public_url, is_case_page_collected, case_page_sha256,
                case_page_cache_path, case_page_captured_at, first_seen_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?)
            ON CONFLICT(normalized_number) DO UPDATE SET
                sei_case_id = CASE WHEN excluded.sei_case_id <> '' THEN excluded.sei_case_id ELSE cases.sei_case_id END,
                sei_type_label = CASE WHEN excluded.sei_type_label <> '' THEN excluded.sei_type_label ELSE cases.sei_type_label END,
                specification = CASE WHEN excluded.specification <> '' THEN excluded.specification ELSE cases.specification END,
                subjects = CASE WHEN excluded.subjects <> '' THEN excluded.subjects ELSE cases.subjects END,
                case_status = excluded.case_status,
                registration_date = CASE WHEN cases.registration_date <> '' THEN cases.registration_date ELSE excluded.registration_date END,
                public_url = excluded.public_url,
                is_case_page_collected = 1,
                case_page_sha256 = excluded.case_page_sha256,
                case_page_cache_path = excluded.case_page_cache_path,
                case_page_captured_at = excluded.case_page_captured_at,
                updated_at = excluded.updated_at
            """,
            (
                parsed.normalized_number, parsed.formatted_number, parsed.sei_case_id, parsed.sei_type_label,
                parsed.specification, parsed.subjects, parsed.case_status, parsed.registration_date,
                parsed.public_url, sha256, cache_path, captured_at, now, now,
            ),
        )
        return self._case_id_for(parsed.normalized_number)

    def _register_related_cases_for_discovery(self, related: tuple[RelatedCaseRef, ...]) -> None:
        linked = [
            DiscoveredCase(r.normalized_number, r.formatted_number, r.public_url)
            for r in related
            if r.public_url
        ]
        self.upsert_discovered_cases(linked)
