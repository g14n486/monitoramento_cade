"""One row of the timeline: a variable, its value (or a pointer to the document that will give it) and its provenance."""

from dataclasses import dataclass

FILLED = "preenchido"
TO_FILL = "a_preencher"


@dataclass(frozen=True, slots=True)
class TimelineEntry:
    """``value`` is None while the row waits for someone to read ``source_title`` (``source_document_id``)."""

    variable: str
    status: str
    value: dict[str, str] | None
    effective_date: str
    date_basis: str
    source_kind: str
    source_ref: str
    source_document_id: str
    source_title: str
    document_kind: str
    trigger_id: str
    trigger_status: str
    matched_text: str
    filled_by: str
    invalidated_by: str = ""
    invalidated_at: str = ""

    @property
    def is_invalidated(self) -> bool:
        return bool(self.invalidated_by)
