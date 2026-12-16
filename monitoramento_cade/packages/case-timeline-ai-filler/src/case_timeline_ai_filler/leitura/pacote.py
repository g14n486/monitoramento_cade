"""One reading pack per document (or per piece of a long one): the fixed instructions, the schema of its family, a small stable context and
the numbered segments of the cleaned text (plan, 3.1, 3.2 and 5.2).

The key of a reading is (sha256, extractor, context hash, prompt version, schema version, piece size, piece): the runner adds the model and
the effort. Nothing that does not change the answer is in it (no dictionary, date or path), so a growing dictionary never asks for a
reread (5.6). A long document is cut between segments, never inside one; segment numbers run over the whole document, so the pieces are
joined in code by simple union.
"""

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass

from case_timeline_ai_filler.cloze.segments import Segment
from case_timeline_ai_filler.leitura.esquema import reading_schema, schema_version, sendable_schema
from case_timeline_ai_filler.leitura.limpeza import reading_segments
from case_timeline_ai_filler.leitura.prompt import INSTRUCTIONS, INTRODUCTION, PROMPT_VERSION
from case_timeline_ai_filler.leitura.vocabulario import body_of, family_of
from case_timeline_builder.extraction.redaction import redact_email_users

READING_VARIABLE = "leitura_documento"
MODEL_KEYS = ("contexto", "documento", "pedaco", "trechos")  # what the runner sends after the instructions; the rest is for the check in code


@dataclass(frozen=True, slots=True)
class ReadingDocument:
    case_number: str
    case_class: str
    interested_parties: tuple[str, ...]
    source_ref: str
    sei_document_id: str
    title: str
    kind: str
    date: str
    unit: str
    author_role: str
    sha256: str
    extractor: str
    pages: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ReadingScope:
    level: str
    justification: str = "motivo"
    piece_chars: int = 24_000
    without_tribunal_phase: bool = False  # 5.7.2, item 1
    without_preparatory: bool = False  # 5.7.2, item 3


def build_reading_packs(document: ReadingDocument, scope: ReadingScope) -> tuple[dict[str, object], ...]:
    family, body = family_of(document.case_class), body_of(document.author_role)
    flags = {"without_tribunal_phase": scope.without_tribunal_phase, "without_preparatory": scope.without_preparatory}
    schema = reading_schema(family, body, scope.level, scope.justification, **flags)
    version = schema_version(family, body, scope.level, scope.justification, **flags)
    context = {"classe": document.case_class or "desconhecida", "processo": document.case_number, "interessados": list(document.interested_parties)}
    context_hash = _digest(json.dumps(context, ensure_ascii=False, sort_keys=True))[:16]
    segments = reading_segments(document.pages, document.kind, document.case_number)
    pieces = split_in_pieces(segments, scope.piece_chars)
    packs = []
    for number, piece in enumerate(pieces, start=1):
        key = {"sha256": document.sha256, "extrator": document.extractor, "contexto": context_hash, "prompt_version": PROMPT_VERSION,
               "schema_version": version, "pedaco_caracteres": scope.piece_chars, "pedaco": number, "pedacos": len(pieces)}
        packs.append({
            "pack_id": _digest("|".join(str(value) for value in key.values()))[:16],
            "variable": READING_VARIABLE, "prompt_version": PROMPT_VERSION, "schema_version": version,
            "instructions": INSTRUCTIONS, "introducao": INTRODUCTION, "response_schema": sendable_schema(schema), "esquema_conferencia": schema,
            "para_o_modelo": list(MODEL_KEYS),
            "leitura": {"chave": key, "familia": family, "orgao": body, "nivel": scope.level, "caracteres_texto": sum(len(s["texto"]) for s in piece)},
            "case_number": document.case_number, "source_ref": document.source_ref,
            "contexto": context,
            "documento": {"sei": document.sei_document_id, "titulo": document.title, "tipo": document.kind, "data": document.date, "unidade": document.unit},
            "pedaco": {"numero": number, "de": len(pieces)},
            "trechos": piece,
        })
    return tuple(packs)


def split_in_pieces(segments: Sequence[Segment], piece_chars: int) -> list[list[dict[str, object]]]:
    """Consecutive segments up to ``piece_chars`` each, numbered from 1 over the whole document; an empty text gives no piece."""
    pieces: list[list[dict[str, object]]] = []
    current: list[dict[str, object]] = []
    size = 0
    for number, segment in enumerate(segments, start=1):
        text = redact_email_users(segment.text)
        if current and size + len(text) > piece_chars:
            pieces.append(current)
            current, size = [], 0
        current.append({"id": number, "pagina": segment.page, "texto": text})
        size += len(text)
    if current:
        pieces.append(current)
    return pieces


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
