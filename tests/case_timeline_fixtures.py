"""Builders for case-timeline tests: the anonymized real case and small synthetic cases."""

import json
from pathlib import Path

from cade_core.models import ExternalAccessRecord, RelatedCaseRef, StoredCase, StoredMovement, StoredProtocol

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures" / "case_timeline"
AC_ORDINARIO_LABEL = "Finalístico: Ato de Concentração Ordinário"
AC_SUMARIO_LABEL = "Finalístico: Ato de Concentração Sumário"
INQUERITO_LABEL = "Finalístico: Inquérito Administrativo"
COLLECTED_AT = 1778371200.0  # 2026-05-10T00:00:00Z
COLLECTED_AFTER_CONVERSION = 1782864000.0  # 2026-07-01T00:00:00Z


def stored_protocol(position: int, title: str, document_date: str = "2026-05-01", *, access: str = "public",
                    cancelled: bool = False, document_id: str = "", sha256: str = "", registration_date: str = "") -> StoredProtocol:
    number = document_id or f"{1000 + position}"
    return StoredProtocol(
        protocol_number=number, sei_document_id=number, document_type=title, document_date=document_date,
        registration_date=registration_date or document_date, unit="SG", access_status=access, public_url="",
        current_file_sha256=sha256, current_file_path="", current_file_format="", downloaded_at="", first_seen_at="", is_cancelled=cancelled,
    )


def stored_movement(order: int, description: str, occurred_at: str = "2026-05-02T10:00:00", referenced_document_id: str = "",
                    unit: str = "SG") -> StoredMovement:
    return StoredMovement(order, f"m{order}", occurred_at, unit, "", description, "", referenced_document_id, "")


def synthetic_case(*, type_label: str = AC_ORDINARIO_LABEL, titles: tuple[tuple[str, str], ...] = (),
                   movements: tuple[tuple, ...] = (), registration_date: str = "2026-04-30", collected_at: float = COLLECTED_AT,
                   **protocol_options: object) -> StoredCase:
    """``titles`` are (title, document_date); ``movements`` are (description, occurred_at[, unit]), oldest first."""
    protocols = tuple(stored_protocol(i, title, date, **protocol_options) for i, (title, date) in enumerate(titles))
    stored_movements = tuple(stored_movement(order, text, when, unit=(rest[0] if rest else "SG"))
                             for order, (text, when, *rest) in enumerate(reversed(movements)))
    return StoredCase(
        case_id=1, normalized_number="08700000001202600", formatted_number="08700.000001/2026-00", sei_case_id="1", sei_type_code="1",
        sei_type_label=type_label, registration_date=registration_date, inclusion_date="", unit="PROT", public_url="",
        is_case_page_collected=True, case_page_cache_path="", case_page_captured_at=collected_at, interested_parties=("Empresa Exemplo S.A.",),
        protocols=protocols, movements=stored_movements,
    )


def real_case() -> StoredCase:
    """Public case 08700.003978/2026-95 (AC ordinário), personal data replaced."""
    raw = json.loads((FIXTURE_DIR / "ac_ordinario_real.json").read_text(encoding="utf-8"))
    header = raw["case"]
    return StoredCase(
        case_id=header["case_id"], normalized_number=header["normalized_number"], formatted_number=header["formatted_number"],
        sei_case_id="", sei_type_code="", sei_type_label=header["sei_type_label"], registration_date=header["registration_date"],
        inclusion_date="", unit=header["unit"], public_url="", is_case_page_collected=True, case_page_cache_path="",
        case_page_captured_at=0.0, interested_parties=tuple(header["interested_parties"]),
        protocols=tuple(_protocol(p) for p in raw["protocols"]),
        movements=tuple(_movement(m) for m in raw["movements"]),
        external_accesses=tuple(ExternalAccessRecord(a["recipient_name"], a["email"], a["email_domain"], a["access_status"], a["occurred_at"]) for a in raw["external_accesses"]),
        related_cases=tuple(RelatedCaseRef(r["normalized_number"], r["formatted_number"], r["relation_type"]) for r in raw["related_cases"]),
    )


def _protocol(raw: dict) -> StoredProtocol:
    return StoredProtocol(
        protocol_number=raw["protocol_number"], sei_document_id=raw["sei_document_id"], document_type=raw["document_type"],
        document_date=raw["document_date"], registration_date=raw["registration_date"], unit=raw["unit"], access_status=raw["access_status"],
        public_url="", current_file_sha256=raw["current_file_sha256"], current_file_path="", current_file_format="", downloaded_at="",
        first_seen_at="", is_cancelled=raw["is_cancelled"],
    )


def _movement(raw: dict) -> StoredMovement:
    return StoredMovement(raw["movement_order"], raw["sei_movement_id"], raw["occurred_at"], raw["unit"], "", raw["description"], "",
                          raw["referenced_document_id"], "")
