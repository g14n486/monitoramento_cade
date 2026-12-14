"""Source records: the smallest observable facts about a case (a document title, a movement, the cadastral type)."""

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum

from cade_case_store.models import StoredCase

CASE_TYPE_REF = "case_type"


class SourceKind(StrEnum):
    """Where a stored fact came from (``source_kind`` of entries and events). Triggers read the first three."""

    CASE_TYPE = "tipo_cadastral"
    DOCUMENT_TITLE = "titulo_do_documento"
    MOVEMENT = "andamento"
    DOCUMENT_TEXT = "texto_do_documento"
    CASE_HEADER = "cabecalho_do_caso"  # the interested parties the case page lists
    PARTICIPATION = "participacao"
    DERIVED = "derivado"  # worked out from other events (a change of rite from two rites)


@dataclass(frozen=True, slots=True)
class SourceRecord:
    """One thing the portal says about a case. The dates stay apart because they mean different things."""

    kind: SourceKind
    ref: str
    text: str
    document_date: str = ""
    registration_date: str = ""
    occurred_at: str = ""
    collected_on: str = ""
    document_id: str = ""
    unit: str = ""


def collect_source_records(case: StoredCase) -> tuple[SourceRecord, ...]:
    """The cadastral type, every document title and every movement of a stored case, in a stable order."""
    records: list[SourceRecord] = []
    if case.sei_type_label:
        records.append(SourceRecord(SourceKind.CASE_TYPE, CASE_TYPE_REF, case.sei_type_label, collected_on=_collection_day(case)))
    records.extend(
        SourceRecord(SourceKind.DOCUMENT_TITLE, f"protocol:{p.protocol_number}", p.document_type, document_date=p.document_date,
                     registration_date=p.registration_date, document_id=p.sei_document_id, unit=p.unit)
        for p in case.protocols
    )
    records.extend(
        SourceRecord(SourceKind.MOVEMENT, f"movement:{m.sei_movement_id}", m.description, occurred_at=m.occurred_at,
                     document_id=m.referenced_document_id, unit=m.unit)
        for m in sorted(case.movements, key=lambda movement: movement.movement_order)
    )
    return tuple(records)


def _collection_day(case: StoredCase) -> str:
    if case.case_page_captured_at <= 0:
        return ""
    return datetime.fromtimestamp(case.case_page_captured_at, tz=timezone.utc).date().isoformat()
