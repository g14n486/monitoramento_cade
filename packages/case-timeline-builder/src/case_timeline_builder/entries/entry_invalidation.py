"""Cancelled documents invalidate the rows derived from them (P-10); the rows stay, marked."""

from dataclasses import replace

from cade_case_store.models import StoredCase
from case_timeline_builder.domain.timeline_entry import TimelineEntry

CANCELLATION_VARIABLE = "documentos_cancelados"


def invalidate_cancelled_documents(entries: tuple[TimelineEntry, ...], case: StoredCase) -> tuple[TimelineEntry, ...]:
    """Mark every row whose source document was cancelled, by a movement (dated) or by the protocol list flag."""
    cancellations = cancellations_by_document(entries, case)
    return tuple(
        replace(entry, invalidated_by=cancellations[entry.source_document_id][0], invalidated_at=cancellations[entry.source_document_id][1])
        if _is_invalidated_by(entry, cancellations) else entry
        for entry in entries
    )


def cancellations_by_document(entries: tuple[TimelineEntry, ...], case: StoredCase) -> dict[str, tuple[str, str]]:
    cancellations = {p.sei_document_id: (f"protocol:{p.protocol_number}", "") for p in case.protocols if p.is_cancelled and p.sei_document_id}
    for entry in entries:
        if entry.variable == CANCELLATION_VARIABLE and entry.value:
            cancellations[entry.value["documento"]] = (entry.source_ref, entry.effective_date)
    return cancellations


def _is_invalidated_by(entry: TimelineEntry, cancellations: dict[str, tuple[str, str]]) -> bool:
    return entry.variable != CANCELLATION_VARIABLE and bool(entry.source_document_id) and entry.source_document_id in cancellations
