"""Writes the child records of a case page: parties, attributes, links, protocols, movements, accesses.

Protocols and movements are upserted by natural key (document number, SEI movement id),
so ``first_seen_at`` records when the monitor first observed each of them.
"""

import sqlite3

from cade_case_store.models import ExternalAccessRecord, ParsedMovement, ParsedProtocol, RelatedCaseRef


def replace_interested_parties(db: sqlite3.Connection, case_id: int, parties: tuple[str, ...]) -> None:
    db.execute("DELETE FROM case_interested_parties WHERE case_id = ?", (case_id,))
    db.executemany(
        "INSERT INTO case_interested_parties (case_id, position, party_name) VALUES (?, ?, ?)",
        [(case_id, position, name) for position, name in enumerate(parties)],
    )

def replace_attributes(db: sqlite3.Connection, case_id: int, attributes: tuple[tuple[str, str], ...]) -> None:
    db.execute("DELETE FROM case_attributes WHERE case_id = ?", (case_id,))
    db.executemany(
        "INSERT OR REPLACE INTO case_attributes (case_id, attr_name, attr_value) VALUES (?, ?, ?)",
        [(case_id, name, value) for name, value in attributes if name and value],
    )

def replace_related_cases(db: sqlite3.Connection, case_id: int, related: tuple[RelatedCaseRef, ...]) -> None:
    db.execute("DELETE FROM related_cases WHERE case_id = ?", (case_id,))
    db.executemany(
        """
        INSERT OR IGNORE INTO related_cases (
            case_id, related_normalized_number, related_formatted_number, relation_type, public_url
        ) VALUES (?, ?, ?, ?, ?)
        """,
        [(case_id, r.normalized_number, r.formatted_number, r.relation_type, r.public_url) for r in related],
    )


def upsert_protocols(db: sqlite3.Connection, case_id: int, protocols: tuple[ParsedProtocol, ...], now: str) -> None:
    db.executemany(
        """
        INSERT INTO case_protocols (
            case_id, position, protocol_number, sei_document_id, document_type,
            document_date, registration_date, unit, unit_name, access_status,
            access_detail, is_cancelled, public_url, first_seen_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(case_id, protocol_number) DO UPDATE SET
            position = excluded.position,
            sei_document_id = excluded.sei_document_id,
            document_type = excluded.document_type,
            document_date = excluded.document_date,
            registration_date = excluded.registration_date,
            unit = excluded.unit,
            unit_name = excluded.unit_name,
            access_status = excluded.access_status,
            access_detail = excluded.access_detail,
            is_cancelled = excluded.is_cancelled,
            public_url = CASE WHEN excluded.public_url <> '' THEN excluded.public_url ELSE case_protocols.public_url END
        """,
        [
            (
                case_id, p.position, p.protocol_number, p.sei_document_id, p.document_type,
                p.document_date, p.registration_date, p.unit, p.unit_name, p.access_status,
                p.access_detail, int(p.is_cancelled), p.public_url, now,
            )
            for p in protocols
        ],
    )

def upsert_movements(db: sqlite3.Connection, case_id: int, movements: tuple[ParsedMovement, ...], now: str) -> None:
    db.executemany(
        """
        INSERT INTO case_movements (
            case_id, movement_order, sei_movement_id, occurred_at, unit, unit_name,
            description, event_category, referenced_document_id, first_seen_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(case_id, sei_movement_id) DO UPDATE SET
            movement_order = excluded.movement_order,
            occurred_at = excluded.occurred_at,
            unit = excluded.unit,
            unit_name = excluded.unit_name,
            description = excluded.description,
            event_category = excluded.event_category,
            referenced_document_id = excluded.referenced_document_id
        """,
        [
            (
                case_id, m.movement_order, m.sei_movement_id, m.occurred_at, m.unit, m.unit_name,
                m.description, m.event_category, m.referenced_document_id, now,
            )
            for m in movements
        ],
    )

def save_external_accesses(db: sqlite3.Connection, case_id: int, accesses: tuple[ExternalAccessRecord, ...]) -> None:
    db.executemany(
        """
        INSERT OR IGNORE INTO case_external_accesses (
            case_id, recipient_name, email, email_domain, access_status, occurred_at
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        [(case_id, a.recipient_name, a.email, a.email_domain, a.access_status, a.occurred_at) for a in accesses],
    )
