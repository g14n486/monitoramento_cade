"""A dated fact about a case, with the document or movement that proves it (the rows of the chronology)."""

from dataclasses import dataclass

DIRECT, INDICATION = "direto", "indicio"
FROM_DOCUMENT_TITLE, FROM_MOVEMENT, FROM_CASE_TYPE, FROM_DOCUMENT_TEXT, DERIVED = "titulo_do_documento", "andamento", "tipo_cadastral", "texto_do_documento", "derivado"


@dataclass(frozen=True, slots=True)
class TimelineEvent:
    """``attribute`` names what changed (classe, rito...); ``from_value`` is empty when the previous value is not proven.

    ``source_ref`` is ``protocol:N`` or ``movement:ID`` (empty for the cadastral type); ``page`` is 0 for titles and movements.
    """

    event_type: str
    occurred_on: str
    date_basis: str
    attribute: str
    from_value: str
    to_value: str
    source_kind: str
    source_ref: str
    source_document_id: str
    source_title: str
    page: int
    excerpt: str
    trigger_id: str
    trigger_status: str
    evidence_strength: str
    invalidated_by: str = ""
    invalidated_at: str = ""

    @property
    def sort_key(self) -> tuple[str, str, str]:
        """Dated events first, oldest first; undated ones last; the document number breaks ties of the same day."""
        return (self.occurred_on[:10] or "9999-99-99", self.source_document_id.zfill(12), self.event_type)

    def as_row(self) -> dict[str, object]:
        """The event as a row of the events table, the shape ``state_as_of`` reads."""
        return {"event_type": self.event_type, "occurred_on": self.occurred_on, "date_basis": self.date_basis, "attribute": self.attribute,
                "to_value": self.to_value, "sei_document_id": self.source_document_id, "document_title": self.source_title, "invalidated_by": self.invalidated_by}

    @property
    def item_key(self) -> str:
        """Names this event across builds (the row id does not survive one): a check or a reviewer's verdict is kept against it."""
        return f"evento:{self.trigger_id}:{self.source_ref}:{self.page}:{self.to_value}"

    @property
    def is_invalidated(self) -> bool:
        return bool(self.invalidated_by)
