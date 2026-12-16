"""A context pack: one document, the few pages of it that matter for one variable, and what the case already established.

The pack is what a model (or a person) is given to answer one question about one document. It carries no
dates or numbers to be "read": those travel as metadata and are never asked for.
"""

import hashlib
import re
from dataclasses import dataclass

from document_text.matching import normalize_for_matching
from ai_reading.answers.schemas import AnswerSchema
from ai_reading.packs.page_selection import DEFAULT_BUDGET_CHARS, select_pages
from document_text.redaction import redact_email_users

PROMPT_VERSION = "3"  # 2: the party list travels only for questions whose answer names parties; 3: contexto beside the quote
INSTRUCTIONS = (
    "Responda somente com o que as páginas abaixo dizem, sem usar conhecimento externo. "
    "Devolva um JSON {\"answer\": {...}, \"quote\": \"trecho literal\", \"page\": N, \"contexto\": \"o que o trecho mostra\"}. "
    "O trecho é a prova: tem de estar copiado, sem alteração, da página N. "
    "O contexto é uma frase curta que diz o que o trecho mostra, nos termos do documento; numa mudança, de quê para quê "
    "(\"o rito mudou de sumário para ordinário\"). "
    "O valor de cada campo tem de ser um dos permitidos em answer_schema. "
    "Se o documento apenas cita um ato anterior, ou não afirma o que se pergunta, devolva {\"answer\": null, \"reason\": \"motivo curto\"}. "
    "Não responda datas, números de documento SEI nem páginas como valores."
)


@dataclass(frozen=True, slots=True)
class PackSource:
    """Everything a pack is made of, already read from the database and the document."""

    schema: AnswerSchema
    case_number: str
    document_id: str
    document_title: str
    document_kind: str
    document_date: str
    document_sha256: str
    source_ref: str
    pages: tuple[str, ...]
    party_names: tuple[str, ...]
    case_state: dict[str, object]
    builder_logic_hash: str
    topic: re.Pattern[str] | None
    budget_chars: int = DEFAULT_BUDGET_CHARS
    topic_terms: tuple[str, ...] = ()  # the terms ``topic`` was built from
    document_unit: str = ""  # the SEI unit that registered the document: a strong hint of who wrote it
    case_type_today: str = ""  # the cadastral type at collection: given as such, never as the type on the document's date


def build_pack(source: PackSource) -> dict[str, object]:
    normalized = tuple(normalize_for_matching(page) for page in source.pages)
    selected = select_pages(source.pages, normalized, source.topic, source.budget_chars)
    return {
        "pack_id": pack_id(source),
        "prompt_version": PROMPT_VERSION,
        "instructions": INSTRUCTIONS,
        "variable": source.schema.variable,
        "question": source.schema.question,
        "answer_schema": source.schema.describe(),
        "case": _case_block(source),
        "document": {"sei_document_id": source.document_id, "title": source.document_title, "kind": source.document_kind,
                     "date": source.document_date, "source_ref": source.source_ref, "sha256": source.document_sha256, "pages_total": len(source.pages)},
        "builder_logic_hash": source.builder_logic_hash,
        "pages": [{"page": number, "text": redact_email_users(text)} for number, text in selected.pages],
        "truncated": selected.truncated,
    }


def _case_block(source: PackSource) -> dict[str, object]:
    """The party list is the bulk of the block (dozens of names repeated in every pack), so only a question that asks for names carries it."""
    block: dict[str, object] = {"number": source.case_number, "state_at_document_date": source.case_state}
    if source.schema.uses_party_names:
        block["parties"] = list(source.party_names)
    return block


def pack_id(source: PackSource) -> str:
    """Changes when the document, the question, the prompt or the builder's logic changes: a stale answer is recognizable by it."""
    key = "|".join((source.case_number, source.schema.variable, source.source_ref, source.document_sha256, PROMPT_VERSION, source.builder_logic_hash,
                    str(source.budget_chars)))
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def pack_characters(pack: dict[str, object]) -> int:
    return sum(len(page["text"]) for page in pack["pages"])  # type: ignore[index]
