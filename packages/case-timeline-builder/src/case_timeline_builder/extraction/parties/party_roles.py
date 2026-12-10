"""The role of an interested party, read from the caption of the pieces that name them by label.

SEI lists every interested party under one heading, so the header cannot say who denounced and who is
accused. The caption of the SG's despachos, notas técnicas, pareceres and votos can:
``Representantes: A e B. Advogados: C. Representadas: D.`` (or ``Requerentes: ...`` in an AC). A party is given
the role of the label whose stretch of text names it; the stretch ends at the next label, a blank line or the
first words of the body. Only page 1 is read: a label in the body of a later page is prose, not a caption.
"""

import re
from dataclasses import dataclass

from text_tools.text_matching import normalize_for_matching
from case_timeline_builder.extraction.case_documents import CaseDocument
from case_timeline_builder.extraction.parties.parties import Party, parties_named_in

DENUNCIANTE, REPRESENTADA, REQUERENTE, ADVOGADO = "denunciante", "representada", "requerente", "advogado"
ROLE_CAPTION_KINDS = ("despacho_instauracao", "despacho_sg", "despacho_decisorio", "nota_tecnica", "parecer", "voto", "relatorio")

_ROLE_BY_LABEL_START = (("representante", DENUNCIANTE), ("representada", REPRESENTADA), ("requerente", REQUERENTE), ("advogad", ADVOGADO))
_LABEL = re.compile(r"(?<!\w)(representantes?|representadas?|requerentes?|advogad[oa]s?)\s*:")
_END_OF_CAPTION = re.compile(r"\n\s*\n|instaure-se|trata-se|ementa\s*:|\bvistos\b")
_MAX_NAMES_SPAN = 500


@dataclass(frozen=True, slots=True)
class PartyRole:
    party_name: str
    role: str
    source_ref: str
    sei_document_id: str
    document_title: str
    effective_date: str
    page: int
    excerpt: str


def find_party_roles(documents: tuple[CaseDocument, ...], parties: tuple[Party, ...]) -> tuple[PartyRole, ...]:
    roles = []
    for document in documents:
        if document.kind in ROLE_CAPTION_KINDS and document.pages:
            roles += _roles_in_caption(document, parties)
    return tuple(roles)


def latest_role_by_party(roles: tuple[PartyRole, ...]) -> dict[str, PartyRole]:
    """The newest caption wins when a party appears under different labels over time."""
    ordered = sorted(roles, key=lambda r: (r.effective_date or "9999", r.sei_document_id.zfill(12)))
    return {role.party_name: role for role in ordered}


def _roles_in_caption(document: CaseDocument, parties: tuple[Party, ...]) -> list[PartyRole]:
    page, normalized = document.pages[0], normalize_for_matching(document.pages[0])
    labels = list(_LABEL.finditer(normalized))
    found = []
    for index, label in enumerate(labels):
        stretch_end = _stretch_end(normalized, label.end(), labels[index + 1].start() if index + 1 < len(labels) else len(normalized))
        role = next(role for start, role in _ROLE_BY_LABEL_START if label.group(1).startswith(start))
        excerpt = " ".join(page[label.start():stretch_end].split())
        found += [PartyRole(name, role, document.source_ref, document.sei_document_id, document.title, document.date, 1, excerpt)
                  for name in parties_named_in(normalized[label.end():stretch_end], parties)]
    return found


def _stretch_end(normalized: str, start: int, next_label: int) -> int:
    stop = _END_OF_CAPTION.search(normalized, start, min(next_label, start + _MAX_NAMES_SPAN))
    return stop.start() if stop else min(next_label, start + _MAX_NAMES_SPAN)
