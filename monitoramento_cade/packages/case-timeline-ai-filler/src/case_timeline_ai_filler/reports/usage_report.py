"""What a run weighs and what it yielded, so the user can see where the effort goes. Every figure here is an estimate.

Tokens are characters divided by four (the same rule ``plan`` uses). Nothing here is read from an API: the filler
never talks to a model, so it cannot know what a model really billed.
"""

import collections
import json
from collections.abc import Sequence

from case_timeline_ai_filler.answers.answer_validation import NO_ANSWER, REJECTED, VALID, Verdict
from case_timeline_ai_filler.packs.pack_builder import PackBatch
from case_timeline_ai_filler.reports.plan import CHARS_PER_TOKEN
from case_timeline_ai_filler.reports.report_bottlenecks import rank_bottlenecks

NOTICE = ("Todos os números são estimados (caracteres / 4) e não é uso medido de API: este pacote não fala com modelo algum. "
          "Para o uso real, leia o painel de quem respondeu.")
LARGEST_PACKS_SHOWN = 5


def estimate_tokens(characters: int) -> int:
    return characters // CHARS_PER_TOKEN


def _pack_characters(pack: dict[str, object]) -> int:
    return len(json.dumps(pack, ensure_ascii=False))


def _page_characters(pack: dict[str, object]) -> int:
    return sum(len(page["text"]) for page in pack["pages"])  # type: ignore[index]


def build_export_report(batch: PackBatch, seconds_to_build: float) -> dict[str, object]:
    packs = list(batch.packs)
    page_chars = sum(_page_characters(p) for p in packs)
    whole_chars = sum(_pack_characters(p) for p in packs)
    repeated = _repeated_pages(packs)
    skipped = dict(collections.Counter(s.reason for s in batch.skipped))
    overhead_share = (whole_chars - page_chars) / whole_chars if whole_chars else 0.0
    repeated_share = repeated["caracteres_repetidos"] / page_chars if page_chars else 0.0  # type: ignore[operator]
    return {
        "aviso": NOTICE, "segundos_para_montar": round(seconds_to_build, 2),
        "total": {"pacotes": len(packs), "caracteres_das_paginas": page_chars, "caracteres_do_pacote": whole_chars,
                  "tokens_estimados_de_entrada": estimate_tokens(whole_chars), "pacotes_truncados": sum(bool(p["truncated"]) for p in packs)},
        "por_variavel": _by_variable(packs), "maiores_pacotes": _largest(packs), "sem_pacote": skipped, "repeticao": repeated,
        "gargalos": rank_bottlenecks(skipped, sum(bool(p["truncated"]) for p in packs), repeated_share, overhead_share),
    }


def _by_variable(packs: list[dict[str, object]]) -> list[dict[str, object]]:
    rows = []
    for variable in sorted({str(p["variable"]) for p in packs}):
        own = [p for p in packs if p["variable"] == variable]
        rows.append({"variavel": variable, "pacotes": len(own), "documentos": len({p["document"]["sei_document_id"] for p in own}),  # type: ignore[index]
                     "paginas_enviadas": sum(len(p["pages"]) for p in own),  # type: ignore[arg-type]
                     "paginas_disponiveis": sum(p["document"]["pages_total"] for p in own),  # type: ignore[index]
                     "tokens_estimados": estimate_tokens(sum(_pack_characters(p) for p in own))})
    return rows


def _largest(packs: list[dict[str, object]]) -> list[dict[str, object]]:
    ranked = sorted(packs, key=_pack_characters, reverse=True)[:LARGEST_PACKS_SHOWN]
    return [{"pack_id": p["pack_id"], "processo": p["case"]["number"], "documento": p["document"]["sei_document_id"],  # type: ignore[index]
             "titulo": p["document"]["title"], "variavel": p["variable"], "tokens_estimados": estimate_tokens(_pack_characters(p)),  # type: ignore[index]
             "paginas": [page["page"] for page in p["pages"]]} for p in ranked]  # type: ignore[index]


def _repeated_pages(packs: list[dict[str, object]]) -> dict[str, object]:
    """A page of one document sent in packs of several variables: the same text paid for more than once."""
    seen: dict[tuple[str, str, int], int] = collections.Counter()
    sizes: dict[tuple[str, str, int], int] = {}
    for pack in packs:
        for page in pack["pages"]:  # type: ignore[attr-defined]
            key = (str(pack["case"]["number"]), str(pack["document"]["sei_document_id"]), page["page"])  # type: ignore[index]
            seen[key] += 1
            sizes[key] = len(page["text"])
    extra = {key: times - 1 for key, times in seen.items() if times > 1}
    characters = sum(sizes[key] * times for key, times in extra.items())
    return {"paginas_repetidas": sum(extra.values()), "caracteres_repetidos": characters, "tokens_repetidos_estimados": estimate_tokens(characters)}


def build_answer_report(packs: Sequence[dict[str, object]], answered: Sequence[tuple[dict[str, object], dict[str, object], Verdict]]) -> dict[str, object]:
    """``answered`` holds, per answer, its pack, the raw response and the verdict the code gave it."""
    by_status = dict(collections.Counter(verdict.status for _, _, verdict in answered))
    valid = by_status.get(VALID, 0)
    input_tokens = estimate_tokens(sum(_pack_characters(pack) for pack, _, _ in answered))
    output_tokens = estimate_tokens(sum(len(json.dumps(response, ensure_ascii=False)) for _, response, _ in answered))
    rejections = collections.Counter(v.reason for _, _, v in answered if v.status == REJECTED and v.reason)
    return {
        "aviso": NOTICE, "pacotes_exportados": len(packs), "respostas": len(answered), "por_status": by_status,
        "rendimento": round(valid / len(answered), 2) if answered else None, "por_variavel": _yield_by_variable(answered),
        "tokens_estimados_de_entrada": input_tokens, "tokens_estimados_de_saida": output_tokens,
        "tokens_estimados_por_resposta_valida": (input_tokens + output_tokens) // valid if valid else None,
        "motivos_de_rejeicao": dict(rejections),
    }


def _yield_by_variable(answered: Sequence[tuple[dict[str, object], dict[str, object], Verdict]]) -> list[dict[str, object]]:
    rows = []
    for variable in sorted({str(pack["variable"]) for pack, _, _ in answered}):
        own = [verdict for pack, _, verdict in answered if pack["variable"] == variable]
        rows.append({"variavel": variable, "respostas": len(own), "validas": sum(v.status == VALID for v in own),
                     "sem_resposta": sum(v.status == NO_ANSWER for v in own)})
    return rows
