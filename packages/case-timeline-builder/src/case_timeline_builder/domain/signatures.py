"""Who signed each document, read from the movements of the case.

The SEI writes one movement per signature ("Assinado Documento 1234 (Nota Técnica 51) por login"), and the unit of
that movement is the unit of the person who signed. The unit that *registered* a document (``author_role``) often is
not the one that wrote or approved it: in the real base 265 of 830 signatures come from another unit (a Despacho
Ordinatório registered by DIAP and signed by CGAA11; a Nota Técnica signed by a coordination and then by the
Superintendent). The first signature names the unit that drafted the piece; the last, the unit that approved it.
"""

import re
from dataclasses import dataclass

from cade_case_store.models import StoredMovement
from case_timeline_builder.domain.author_roles import author_role

_SIGNED = re.compile(r"^Assinado Documento (\d+)(?: \(.*\))? por (\S+)\s*$")  # the type in parentheses is missing in some (2021)


@dataclass(frozen=True, slots=True)
class DocumentSignature:
    sei_document_id: str
    position: int  # 1 = first to sign
    signed_at: str
    unit: str
    signer: str  # the SEI login, as the public portal prints it
    role: str


def document_signatures(movements: tuple[StoredMovement, ...]) -> tuple[DocumentSignature, ...]:
    """Every signature, grouped by document in the order signed (time, then the portal's order: newest movement first)."""
    found = []
    for movement in sorted(movements, key=lambda m: (m.occurred_at, -m.movement_order)):
        match = _SIGNED.match(movement.description.strip())
        if match:
            found.append((match.group(1), movement.occurred_at, movement.unit, match.group(2)))
    positions: dict[str, int] = {}
    signatures = []
    for document, signed_at, unit, signer in found:
        positions[document] = positions.get(document, 0) + 1
        signatures.append(DocumentSignature(document, positions[document], signed_at, unit, signer, author_role(unit)))
    return tuple(sorted(signatures, key=lambda s: (s.sei_document_id, s.position)))
