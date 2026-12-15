"""Tying a value found in a text to a party, and keeping the candidates when it cannot be tied.

The narrower the shared unit, the stronger the tie: the same line, then the same paragraph. When several
parties share the unit, or none does, no owner is claimed and the parties seen at the widest unit that has
any are kept as candidates, so a later, better step can choose among them without re-reading the document.
"""

from dataclasses import dataclass

from case_timeline_builder.extraction.parties.parties import Party, parties_named_in
from case_timeline_builder.extraction.text_blocks import line_around, paragraph_around

SAME_LINE = "mesma_linha"
SAME_PARAGRAPH = "mesmo_paragrafo"
NONE = "nenhuma"
SCOPE_LINE, SCOPE_PARAGRAPH, SCOPE_DOCUMENT, SCOPE_CASE = "linha", "paragrafo", "documento", "processo"


@dataclass(frozen=True, slots=True)
class Attribution:
    subject: str
    basis: str
    candidates: tuple[str, ...]
    candidates_scope: str


def attribute_value(page_text: str, start: int, end: int, parties: tuple[Party, ...], document_parties: tuple[str, ...],
                    case_party_names: tuple[str, ...]) -> Attribution:
    # ``page_text`` is the normalized page; offsets equal those of the original text.
    for unit, basis, scope in ((line_around(page_text, start, end), SAME_LINE, SCOPE_LINE),
                               (paragraph_around(page_text, start, end), SAME_PARAGRAPH, SCOPE_PARAGRAPH)):
        named = parties_named_in(unit, parties)
        if len(named) == 1:
            return Attribution(named[0], basis, named, scope)
        if named:
            return Attribution("", NONE, named, scope)
    if document_parties:
        return Attribution("", NONE, document_parties, SCOPE_DOCUMENT)
    return Attribution("", NONE, case_party_names, SCOPE_CASE)
