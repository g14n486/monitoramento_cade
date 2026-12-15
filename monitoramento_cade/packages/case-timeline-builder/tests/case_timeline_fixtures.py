"""Builders for case-timeline tests: the anonymized real case and small synthetic cases."""

import json
from pathlib import Path

from cade_case_store.models import ExternalAccessRecord, RelatedCaseRef, StoredCase, StoredMovement, StoredProtocol
from case_timeline_builder.testing import (AC_ORDINARIO_LABEL, AC_SUMARIO_LABEL, COLLECTED_AFTER_CONVERSION, COLLECTED_AT, INQUERITO_LABEL,  # noqa: F401 (re-exported)
                                           stored_movement, stored_protocol, synthetic_case)  # noqa: F401

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures" / "case_timeline"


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
