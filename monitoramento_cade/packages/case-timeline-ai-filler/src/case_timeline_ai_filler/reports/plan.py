"""The free first step: how many rows wait to be filled, how many can have a pack, what it would weigh, and why the others cannot."""

import collections

from case_timeline_ai_filler.packs.context_pack import pack_characters
from case_timeline_ai_filler.packs.pack_builder import PackBatch

CHARS_PER_TOKEN = 4  # rough rule of thumb for Portuguese text; only to size the work, not to bill it


def summarize_plan(batch: PackBatch) -> list[dict[str, object]]:
    """Per variable: packs ready, total characters, a rough token estimate, and the skipped rows by reason."""
    variables = sorted({p["variable"] for p in batch.packs} | {s.variable for s in batch.skipped})  # type: ignore[type-var]
    summary = []
    for variable in variables:
        packs = [p for p in batch.packs if p["variable"] == variable]
        reasons = collections.Counter(s.reason for s in batch.skipped if s.variable == variable)
        characters = sum(pack_characters(p) for p in packs)
        summary.append({"variavel": variable, "pacotes": len(packs), "linhas_sem_pacote": sum(reasons.values()), "motivos": dict(reasons),
                        "caracteres": characters, "tokens_estimados": characters // CHARS_PER_TOKEN,
                        "pacotes_truncados": sum(bool(p["truncated"]) for p in packs)})
    return summary
