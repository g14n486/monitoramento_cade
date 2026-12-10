"""A fill-in-the-blanks pack: the statement, the closed options, the given facts and the numbered segments, plus its own answer schema.

The pack carries the complete JSON Schema of its answer (``response_schema``): every blank is an enum of its options and
the evidence is an enum of this pack's segment ids, so a model asked with that schema cannot cite a segment that does not
exist nor answer outside the options. The runner, which imports no project code, uses the schema as it comes.
The keys the store reads (``case.number``, ``document.source_ref``, ``document.sha256``, ``prompt_version``,
``builder_logic_hash``) sit where every other pack has them; ``pages`` holds the shown text per page for the size reports.
"""

import hashlib
import json
from collections.abc import Sequence

from case_timeline_ai_filler.cloze.blanks import ClozeQuestion, ClozeSpec, PackTarget
from case_timeline_ai_filler.cloze.segments import Segment
from case_timeline_builder.extraction.redaction import redact_email_users

CLOZE_FORMAT = "lacunas"
MAX_EVIDENCE = 3
CLOZE_INSTRUCTIONS = (
    "Complete as lacunas do enunciado só com o que os trechos numerados dizem, sem conhecimento externo. Para cada lacuna escolha uma das "
    "opções; se os trechos não afirmam, escolha nao_afirma. Em provas, liste os números (F1, F2…) dos trechos que mostram a resposta; "
    "deixe vazio se todas as lacunas forem nao_afirma. Os dados em 'dados' já são conhecidos: não os conteste."
)


def is_cloze_pack(pack: dict[str, object]) -> bool:
    return pack.get("format") == CLOZE_FORMAT


def build_cloze_pack(question: ClozeQuestion, target: PackTarget, spec: ClozeSpec, segments: Sequence[Segment]) -> dict[str, object]:
    numbered = [{"id": f"F{number}", "pagina": segment.page, "texto": redact_email_users(segment.text)} for number, segment in enumerate(segments, start=1)]
    blanks = {blank.name: {"opcoes": list(blank.choices), "dica": blank.hint} for blank in spec.blanks}
    return {
        "format": CLOZE_FORMAT,
        "pack_id": _pack_id(question, target, spec, numbered),
        "prompt_version": question.prompt_version,
        "instructions": CLOZE_INSTRUCTIONS,
        "variable": question.variable,
        "case": {"number": target.case_number},
        "document": {**target.document, "source_ref": target.source_ref, "sha256": target.document_sha256},
        "builder_logic_hash": target.builder_logic_hash,
        "enunciado": spec.statement.format(**{blank.name: f"[{blank.name}]" for blank in spec.blanks}),
        "lacunas": blanks,
        "dados": spec.known,
        "trechos": numbered,
        "candidato": spec.candidate,
        "ancoras": {"textos": list(spec.anchors), "por_digitos": spec.anchor_by_digits},
        "pages": _pages_shown(numbered),
        "truncated": False,
        "response_schema": _response_schema(blanks, [segment["id"] for segment in numbered]),
    }


def _response_schema(blanks: dict[str, dict[str, object]], segment_ids: list[str]) -> dict[str, object]:
    answer = {"type": "object", "properties": {name: {"type": "string", "enum": blank["opcoes"]} for name, blank in blanks.items()},
              "required": list(blanks), "additionalProperties": False}
    evidence = {"type": "array", "items": {"type": "string", "enum": segment_ids}, "maxItems": MAX_EVIDENCE, "uniqueItems": True}
    return {"type": "object", "properties": {"answer": answer, "provas": evidence}, "required": ["answer", "provas"], "additionalProperties": False}


def _pages_shown(numbered: list[dict[str, object]]) -> list[dict[str, object]]:
    by_page: dict[int, list[str]] = {}
    for segment in numbered:
        by_page.setdefault(int(segment["pagina"]), []).append(str(segment["texto"]))  # type: ignore[call-overload]
    return [{"page": page, "text": " ".join(texts)} for page, texts in by_page.items()]


def _pack_id(question: ClozeQuestion, target: PackTarget, spec: ClozeSpec, numbered: list[dict[str, object]]) -> str:
    """Changes with the item, the document, the question's version, the options and the text shown: a stale answer is recognizable by it."""
    shown = json.dumps([spec.statement, [(b.name, b.choices) for b in spec.blanks], spec.known, numbered], ensure_ascii=False, sort_keys=True, default=str)
    key = "|".join((target.case_number, question.variable, target.source_ref, target.document_sha256, question.prompt_version, shown))
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
