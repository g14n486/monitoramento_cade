"""Rule-based reading of SEI "Lista de Andamentos" (no LLM involved).

From the movement descriptions it derives: an event category per movement, the
documents that were cancelled, the external users who were granted (or lost)
access, linked processes (restricted appendices, moved documents, annexed
processes) and whether the case was archived.
The phrases come from real SEI/CADE pages; those marked "unverified" follow the
architecture proposal and have no sample yet.
"""

import re
from dataclasses import dataclass, replace

from cade_case_store.identifiers import format_process_number, normalize_process_number
from cade_case_store.models import ExternalAccessRecord, ParsedMovement, RelatedCaseRef

ACCESS_GRANTED = "granted"
ACCESS_REVOKED = "revoked"
CASE_ACTIVE = "active"
CASE_ARCHIVED = "archived"
RELATION_RESTRICTED_APPENDIX = "restricted_appendix"
RELATION_DOCUMENT_MOVED = "document_moved"
RELATION_ANNEXED = "annexed"  # annexed to this process, as it stands after the last attach or detach

_PROCESS_NUMBER = r"\d{5}\.\d{6}/\d{4}-\d{2}"
_EXTERNAL_ACCESS = re.compile(
    r"(?P<verb>Disponibilizado acesso externo|Cancelad[ao] (?:a )?disponibiliza[çc][ãa]o(?: de acesso externo)?)"  # revoke: unverified
    r"\s+para\s+(?P<name>.+?)\s*\((?P<email>[^()\s]+@[^()\s]+)\)",
    re.IGNORECASE,
)
_CANCELLED_DOCUMENT = re.compile(r"Cancelad[ao] documento\s+(\d+)", re.IGNORECASE)  # unverified
_DOCUMENT_REFERENCE = re.compile(r"documento(?: externo (?:p[úu]blico|restrito))?\s+(\d{5,})", re.IGNORECASE)
_RESTRICTED_APPENDIX = re.compile(rf"Gerado apartado.*?sob\s+(?:o\s+)?n\.?[º°o]\.?\s*({_PROCESS_NUMBER})", re.IGNORECASE)
_DOCUMENT_MOVED = re.compile(rf"movido para o processo\s+({_PROCESS_NUMBER})", re.IGNORECASE)
# Read in the receiving process: "Processo 08700.006672/2020-03 anexado", "Processo … desanexado. erro técnico".
_ANNEXATION = re.compile(rf"^Processo\s+({_PROCESS_NUMBER})\s+(anexado|desanexado)\b", re.IGNORECASE)
_ARCHIVING = re.compile(
    r"processo (?:foi )?arquivado|arquivamento do processo|arquivad[oa] o processo|conclu[ií]d[oa] e arquivad[oa]",
    re.IGNORECASE,
)  # unverified
_REOPENING = re.compile(r"Reabertura do processo", re.IGNORECASE)

_CATEGORY_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("external_access_granted", re.compile(r"Disponibilizado acesso externo", re.IGNORECASE)),
    ("external_access_revoked", re.compile(r"Cancelad[ao] (?:a )?disponibiliza", re.IGNORECASE)),
    ("document_cancelled", _CANCELLED_DOCUMENT),
    ("restricted_appendix_created", _RESTRICTED_APPENDIX),
    ("document_moved", _DOCUMENT_MOVED),
    ("process_detached", re.compile(rf"^Processo\s+{_PROCESS_NUMBER}\s+desanexado\b", re.IGNORECASE)),
    ("process_annexed", re.compile(rf"^Processo\s+{_PROCESS_NUMBER}\s+anexado\b", re.IGNORECASE)),
    ("document_registered", re.compile(r"Registro de documento externo", re.IGNORECASE)),
    ("document_signed", re.compile(r"Assinado Documento", re.IGNORECASE)),
    ("document_published", re.compile(r"Publica[çc][ãa]o do documento", re.IGNORECASE)),
    ("case_archived", _ARCHIVING),
    ("unit_reopened", _REOPENING),  # "Reabertura do processo na unidade": a unit takes the task up again (P-09), not the case
    ("unit_transfer", re.compile(r"Processo (?:remetido|recebido)|Conclus[ãa]o do processo na unidade", re.IGNORECASE)),
)


@dataclass(frozen=True, slots=True)
class MovementAnalysis:
    movements: tuple[ParsedMovement, ...]
    cancelled_document_ids: frozenset[str]
    external_accesses: tuple[ExternalAccessRecord, ...]
    related_cases: tuple[RelatedCaseRef, ...]
    case_status: str


def analyze_movements(movements: tuple[ParsedMovement, ...]) -> MovementAnalysis:
    """Categorize movements and extract cancellations, accesses, linked cases, and status."""
    categorized = tuple(_categorize(movement) for movement in movements)
    oldest_first = sorted(categorized, key=lambda m: m.movement_order, reverse=True)
    return MovementAnalysis(
        movements=categorized,
        cancelled_document_ids=frozenset(_cancelled_document_ids(categorized)),
        external_accesses=tuple(_external_accesses(oldest_first)),
        related_cases=(*_related_cases(oldest_first), *_annexed_processes(oldest_first)),
        case_status=_final_case_status(oldest_first),
    )


def _categorize(movement: ParsedMovement) -> ParsedMovement:
    category = next((name for name, pattern in _CATEGORY_RULES if pattern.search(movement.description)), "other")
    reference = _DOCUMENT_REFERENCE.search(movement.description)
    return replace(
        movement,
        event_category=category,
        referenced_document_id=reference[1] if reference else "",
    )


def _cancelled_document_ids(movements: tuple[ParsedMovement, ...]) -> list[str]:
    return [m[1] for movement in movements if (m := _CANCELLED_DOCUMENT.search(movement.description))]


def _external_accesses(oldest_first: list[ParsedMovement]) -> list[ExternalAccessRecord]:
    records = []
    for movement in oldest_first:
        match = _EXTERNAL_ACCESS.search(movement.description)
        if match is None:
            continue
        email = match["email"].lower()
        records.append(
            ExternalAccessRecord(
                recipient_name=" ".join(match["name"].split()),
                email=email,
                email_domain=email.rpartition("@")[2],
                access_status=ACCESS_GRANTED if match["verb"].lower().startswith("disponibilizado") else ACCESS_REVOKED,
                occurred_at=movement.occurred_at,
            )
        )
    return records


def _related_cases(oldest_first: list[ParsedMovement]) -> list[RelatedCaseRef]:
    """Linked processes by number; a restricted appendix outranks a mere document move."""
    relation_by_number: dict[str, str] = {}
    for movement in oldest_first:
        if appendix := _RESTRICTED_APPENDIX.search(movement.description):
            relation_by_number[appendix[1]] = RELATION_RESTRICTED_APPENDIX
        elif moved := _DOCUMENT_MOVED.search(movement.description):
            relation_by_number.setdefault(moved[1], RELATION_DOCUMENT_MOVED)
    return [
        RelatedCaseRef(normalize_process_number(number), format_process_number(number), relation)
        for number, relation in relation_by_number.items()
    ]


def _annexed_processes(oldest_first: list[ParsedMovement]) -> list[RelatedCaseRef]:
    """Processes annexed to this one now: the last attach or detach of each pair decides (several can share the same minute).
    Kept apart from the other links, which rank against each other: being annexed is a fact of its own."""
    is_annexed: dict[str, bool] = {}
    for movement in oldest_first:
        if match := _ANNEXATION.search(movement.description.strip()):
            is_annexed[match[1]] = match[2].lower() == "anexado"
    return [RelatedCaseRef(normalize_process_number(number), format_process_number(number), RELATION_ANNEXED)
            for number, annexed in is_annexed.items() if annexed]


def _final_case_status(oldest_first: list[ParsedMovement]) -> str:
    status = CASE_ACTIVE
    for movement in oldest_first:
        if _ARCHIVING.search(movement.description):
            status = CASE_ARCHIVED
        elif status == CASE_ARCHIVED and _REOPENING.search(movement.description):
            status = CASE_ACTIVE
    return status
