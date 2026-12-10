"""Query and hydration helpers for stored cases and pending queues in cade.sqlite3."""

import sqlite3
from collections.abc import Callable

from cade_case_store.models import (
    DiscoveredCase,
    ExternalAccessRecord,
    RelatedCaseRef,
    StoredCase,
    StoredMovement,
    StoredProtocol,
)


def query_stored_cases(
    connection: sqlite3.Connection,
    *,
    interested: str = "",
    case_type: str = "",
    start_date: str = "",
    end_date: str = "",
    unit: str = "",
    normalized_number: str = "",
) -> list[StoredCase]:
    """Query cases with optional filters and hydrate child collections."""
    clauses: list[str] = []
    params: list[object] = []
    if normalized_number:
        clauses.append("c.normalized_number = ?")
        params.append(normalized_number)
    if case_type:
        clauses.append("(c.sei_type_label LIKE ? OR c.sei_type_code = ?)")
        params.extend((f"%{case_type}%", case_type))
    if start_date:
        clauses.append("c.registration_date >= ?")
        params.append(start_date)
    if end_date:
        clauses.append("c.registration_date <= ? AND c.registration_date <> ''")
        params.append(end_date)
    if interested:
        clauses.append(
            "EXISTS (SELECT 1 FROM case_interested_parties cip "
            "WHERE cip.case_id = c.case_id AND cip.party_name LIKE ?)"
        )
        params.append(f"%{interested}%")
    if unit:
        clauses.append(
            "(c.unit LIKE ? OR EXISTS (SELECT 1 FROM case_protocols cp "
            "WHERE cp.case_id = c.case_id AND cp.unit LIKE ?))"
        )
        params.extend((f"%{unit}%", f"%{unit}%"))

    where_sql = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    rows = connection.execute(f"SELECT c.* FROM cases c{where_sql} ORDER BY c.formatted_number", params).fetchall()
    return [_hydrate_case(connection, row) for row in rows]


def every_document_type(_document_type: str) -> bool:
    return True


def list_pending_cases(
    connection: sqlite3.Connection,
    *,
    download_documents: bool,
    case_type: str = "",
    wanted_document_type: Callable[[str], bool] = every_document_type,
) -> list[DiscoveredCase]:
    """Known cases with an uncollected case page or, when downloading, a pending public document of a wanted type."""
    clauses = ["c.public_url <> ''"]
    params: list[object] = []
    if case_type:
        clauses.append("(c.sei_type_label LIKE ? OR c.sei_type_code = ?)")
        params.extend((f"%{case_type}%", case_type))
    rows = connection.execute(
        f"""
        SELECT c.case_id, c.is_case_page_collected, c.normalized_number, c.formatted_number, c.public_url, c.sei_type_code,
               c.sei_type_label, c.inclusion_date, c.unit, c.unit_name, c.search_url
        FROM cases c WHERE {" AND ".join(clauses)}
        ORDER BY c.is_case_page_collected ASC, c.updated_at ASC
        """,
        params,
    ).fetchall()
    with_wanted_documents = _cases_with_pending_documents(connection, wanted_document_type) if download_documents else set()
    return [
        discovered_case_from_row(row)
        for row in rows
        if not row["is_case_page_collected"] or row["case_id"] in with_wanted_documents
    ]


def _cases_with_pending_documents(connection: sqlite3.Connection, wanted_document_type: Callable[[str], bool]) -> set[int]:
    pending = connection.execute(
        "SELECT DISTINCT case_id, document_type FROM case_protocols "
        "WHERE access_status = 'public' AND is_cancelled = 0 AND current_file_path = ''"
    )
    return {case_id for case_id, document_type in pending if wanted_document_type(document_type)}


def discovered_case_from_row(row: sqlite3.Row) -> DiscoveredCase:
    return DiscoveredCase(
        normalized_number=str(row["normalized_number"]),
        formatted_number=str(row["formatted_number"]),
        public_url=str(row["public_url"]),
        sei_type_code=str(row["sei_type_code"]),
        sei_type_label=str(row["sei_type_label"]),
        inclusion_date=str(row["inclusion_date"]),
        unit=str(row["unit"]),
        unit_name=str(row["unit_name"]),
        search_url=str(row["search_url"]),
    )


def _hydrate_case(connection: sqlite3.Connection, row: sqlite3.Row) -> StoredCase:
    case_id = int(row["case_id"])
    return StoredCase(
        case_id=case_id,
        normalized_number=str(row["normalized_number"]),
        formatted_number=str(row["formatted_number"]),
        sei_case_id=str(row["sei_case_id"]),
        sei_type_code=str(row["sei_type_code"]),
        sei_type_label=str(row["sei_type_label"]),
        specification=str(row["specification"]),
        subjects=str(row["subjects"]),
        case_status=str(row["case_status"]),
        registration_date=str(row["registration_date"]),
        inclusion_date=str(row["inclusion_date"]),
        unit=str(row["unit"]),
        unit_name=str(row["unit_name"]),
        public_url=str(row["public_url"]),
        is_case_page_collected=bool(row["is_case_page_collected"]),
        case_page_cache_path=str(row["case_page_cache_path"]),
        case_page_captured_at=float(row["case_page_captured_at"]),
        interested_parties=_load_parties(connection, case_id),
        attributes=_load_attributes(connection, case_id),
        related_cases=_load_related_cases(connection, case_id),
        external_accesses=_load_external_accesses(connection, case_id),
        protocols=_load_protocols(connection, case_id),
        movements=_load_movements(connection, case_id),
    )


def _load_parties(connection: sqlite3.Connection, case_id: int) -> tuple[str, ...]:
    rows = connection.execute(
        "SELECT party_name FROM case_interested_parties WHERE case_id = ? ORDER BY position", (case_id,)
    )
    return tuple(str(r[0]) for r in rows)


def _load_attributes(connection: sqlite3.Connection, case_id: int) -> tuple[tuple[str, str], ...]:
    rows = connection.execute(
        "SELECT attr_name, attr_value FROM case_attributes WHERE case_id = ? ORDER BY attr_name", (case_id,)
    )
    return tuple((str(r["attr_name"]), str(r["attr_value"])) for r in rows)


def _load_related_cases(connection: sqlite3.Connection, case_id: int) -> tuple[RelatedCaseRef, ...]:
    rows = connection.execute(
        "SELECT * FROM related_cases WHERE case_id = ? ORDER BY related_formatted_number", (case_id,)
    )
    return tuple(
        RelatedCaseRef(
            str(r["related_normalized_number"]), str(r["related_formatted_number"]),
            str(r["relation_type"]), str(r["public_url"]),
        )
        for r in rows
    )


def _load_external_accesses(connection: sqlite3.Connection, case_id: int) -> tuple[ExternalAccessRecord, ...]:
    rows = connection.execute(
        "SELECT * FROM case_external_accesses WHERE case_id = ? ORDER BY occurred_at, access_id", (case_id,)
    )
    return tuple(
        ExternalAccessRecord(
            str(r["recipient_name"]), str(r["email"]), str(r["email_domain"]),
            str(r["access_status"]), str(r["occurred_at"]),
        )
        for r in rows
    )


def _load_protocols(connection: sqlite3.Connection, case_id: int) -> tuple[StoredProtocol, ...]:
    rows = connection.execute("SELECT * FROM case_protocols WHERE case_id = ? ORDER BY position", (case_id,))
    return tuple(
        StoredProtocol(
            protocol_number=str(r["protocol_number"]), sei_document_id=str(r["sei_document_id"]),
            document_type=str(r["document_type"]), document_date=str(r["document_date"]),
            registration_date=str(r["registration_date"]), unit=str(r["unit"]), unit_name=str(r["unit_name"]),
            access_status=str(r["access_status"]), access_detail=str(r["access_detail"]),
            is_cancelled=bool(r["is_cancelled"]), public_url=str(r["public_url"]),
            current_file_sha256=str(r["current_file_sha256"]), current_file_path=str(r["current_file_path"]),
            current_file_format=str(r["current_file_format"]), downloaded_at=str(r["downloaded_at"]),
            first_seen_at=str(r["first_seen_at"]),
        )
        for r in rows
    )


def _load_movements(connection: sqlite3.Connection, case_id: int) -> tuple[StoredMovement, ...]:
    rows = connection.execute("SELECT * FROM case_movements WHERE case_id = ? ORDER BY movement_order", (case_id,))
    return tuple(
        StoredMovement(
            movement_order=int(r["movement_order"]), sei_movement_id=str(r["sei_movement_id"]),
            occurred_at=str(r["occurred_at"]), unit=str(r["unit"]), unit_name=str(r["unit_name"]),
            description=str(r["description"]), event_category=str(r["event_category"]),
            referenced_document_id=str(r["referenced_document_id"]), first_seen_at=str(r["first_seen_at"]),
        )
        for r in rows
    )
