"""Observations: typed values found in a document's text, kept even when no party can be tied to them."""

from dataclasses import dataclass

from case_timeline_builder.extraction.values.attribution import attribute_value
from case_timeline_builder.extraction.parties.parties import Party, parties_named_in
from case_timeline_builder.extraction.case_documents import CaseDocument
from case_timeline_builder.extraction.values.extractors import EXTRACTORS, Extractor
from case_timeline_builder.extraction.redaction import redact_email_users
from case_timeline_builder.extraction.text_blocks import context_around


@dataclass(frozen=True, slots=True)
class Observation:
    kind: str
    value: str
    source_ref: str
    sei_document_id: str
    page: int
    subject: str
    subject_basis: str
    candidates: tuple[str, ...]
    candidates_scope: str
    matched_text: str
    context: str
    extractor_id: str
    extractor_status: str

    @property
    def item_key(self) -> str:
        """Names this observation across builds; two unowned readings of the same value on the same page are the same fact and share it."""
        return f"observacao:{self.kind}:{self.source_ref}:{self.page}:{self.value}:{self.subject}"


def extract_observations(documents: tuple[CaseDocument, ...], parties: tuple[Party, ...], case_party_names: tuple[str, ...],
                         kinds_to_extract: frozenset[str], extractors: tuple[Extractor, ...] = EXTRACTORS) -> tuple[Observation, ...]:
    """Observations of every document of a wanted kind that has text, without repeating the same value on a page."""
    found: dict[tuple, Observation] = {}
    for document in documents:
        if document.kind not in kinds_to_extract:
            continue
        document_parties = parties_named_in(" ".join(document.normalized_pages), parties)
        for page_number, (page_text, normalized_page) in enumerate(zip(document.pages, document.normalized_pages, strict=True), start=1):
            for extractor in extractors:
                for match in extractor.pattern.finditer(page_text):
                    value = extractor.normalize(match)
                    if value is None:
                        continue
                    attribution = attribute_value(normalized_page, match.start(), match.end(), parties, document_parties, case_party_names)
                    key = (document.source_ref, extractor.kind, value, page_number, attribution.subject, attribution.candidates)
                    found.setdefault(key, Observation(
                        extractor.kind, value, document.source_ref, document.sei_document_id, page_number, attribution.subject, attribution.basis,
                        attribution.candidates, attribution.candidates_scope, redact_email_users(match[0]),
                        redact_email_users(context_around(page_text, match.start(), match.end())), extractor.extractor_id, extractor.status))
    return tuple(found.values())
