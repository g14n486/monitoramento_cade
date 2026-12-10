"""A fill-in-the-blanks pack: the statement, the closed options, the given facts and the numbered segments, plus its own answer schema.

The pack carries the complete JSON Schema of its answer (``response_schema``): every blank is an enum of its options and
the evidence is an enum of this pack's segment ids, so a model asked with that schema cannot cite a segment that does not
exist nor answer outside the options. The runner, which imports no project code, uses the schema as it comes.
The keys the store reads (``case.number``, ``document.source_ref``, ``document.sha256``, ``prompt_version``,
``builder_logic_hash``) sit where every other pack has them; ``pages`` holds the shown text per page for the size reports.
"""

import hashlib
import json
import random
from collections.abc import Sequence

from case_timeline_ai_filler.cloze.blanks import NOT_STATED, Blank, ClozeQuestion, ClozeSpec, PackTarget
from case_timeline_ai_filler.cloze.protocols import ORIGINAL, ClozeProtocol
from case_timeline_ai_filler.cloze.segments import Segment
from case_timeline_builder.extraction.redaction import redact_email_users

CLOZE_FORMAT = "lacunas"
MAX_EVIDENCE = 3


def is_cloze_pack(pack: dict[str, object]) -> bool:
    return pack.get("format") == CLOZE_FORMAT


def build_cloze_pack(question: ClozeQuestion, target: PackTarget, spec: ClozeSpec, segments: Sequence[Segment],
                     protocol: ClozeProtocol = ORIGINAL) -> dict[str, object]:
    numbered = [{"id": f"F{number}", "pagina": segment.page, "texto": redact_email_users(segment.text)} for number, segment in enumerate(segments, start=1)]
    blanks = {blank.name: {"opcoes": _options_shown(blank, target, protocol), "dica": blank.hint} for blank in spec.blanks}
    shown_data = {**spec.known, **spec.priors} if protocol.shows_priors else dict(spec.known)
    prompt_version = protocol.prompt_version(question.prompt_version)
    return {
        "format": CLOZE_FORMAT,
        "pack_id": _pack_id(question.variable, prompt_version, target, [spec.statement, blanks, shown_data, numbered]),
        "prompt_version": prompt_version,
        "instructions": protocol.instructions,
        "variable": question.variable,
        "case": {"number": target.case_number},
        "document": {**target.document, "source_ref": target.source_ref, "sha256": target.document_sha256},
        "builder_logic_hash": target.builder_logic_hash,
        "enunciado": spec.statement.format(**{blank.name: f"[{blank.name}]" for blank in spec.blanks}),
        "lacunas": blanks,
        "dados": shown_data,
        "trechos": numbered,
        "candidato": spec.candidate,
        "ancoras": {"textos": list(spec.anchors), "por_digitos": spec.anchor_by_digits},
        "pages": _pages_shown(numbered),
        "truncated": False,
        "response_schema": _response_schema(blanks, [segment["id"] for segment in numbered], protocol.evidence_first),
    }


def _options_shown(blank: Blank, target: PackTarget, protocol: ClozeProtocol) -> list[str]:
    """The options in the question's order, or in a shuffle fixed by the item (the same pack always has the same order); nao_afirma last."""
    options = [option for option in blank.choices if option != NOT_STATED]
    if protocol.shuffles_options:
        seed = hashlib.sha256("|".join((target.case_number, target.source_ref, blank.name)).encode("utf-8")).hexdigest()
        random.Random(seed).shuffle(options)
    return [*options, NOT_STATED]


def _response_schema(blanks: dict[str, dict[str, object]], segment_ids: list[str], evidence_first: bool) -> dict[str, object]:
    """Evidence first lists ``provas`` before ``answer``, assuming the model writes the properties in that order (to be checked on the first run)."""
    answer = {"type": "object", "properties": {name: {"type": "string", "enum": blank["opcoes"]} for name, blank in blanks.items()},
              "required": list(blanks), "additionalProperties": False}
    evidence = {"type": "array", "items": {"type": "string", "enum": segment_ids}, "maxItems": MAX_EVIDENCE, "uniqueItems": True}
    order = ("provas", "answer") if evidence_first else ("answer", "provas")
    parts = {"answer": answer, "provas": evidence}
    return {"type": "object", "properties": {name: parts[name] for name in order}, "required": list(order), "additionalProperties": False}


def _pages_shown(numbered: list[dict[str, object]]) -> list[dict[str, object]]:
    by_page: dict[int, list[str]] = {}
    for segment in numbered:
        by_page.setdefault(int(segment["pagina"]), []).append(str(segment["texto"]))  # type: ignore[call-overload]
    return [{"page": page, "text": " ".join(texts)} for page, texts in by_page.items()]


def _pack_id(variable: str, prompt_version: str, target: PackTarget, shown: list[object]) -> str:
    """Changes with the item, the document, the question's version and protocol, the options and the text shown: a stale answer is recognizable by it."""
    text = json.dumps(shown, ensure_ascii=False, sort_keys=True, default=str)
    key = "|".join((target.case_number, variable, target.source_ref, target.document_sha256, prompt_version, text))
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
