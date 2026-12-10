"""Judging a file of answers against the packs it answers, without touching the database."""

from collections.abc import Iterable
from dataclasses import dataclass

from case_timeline_ai_filler.answers.answer_validation import Verdict, validate_answer


@dataclass(frozen=True, slots=True)
class EvaluatedAnswers:
    answered: tuple[tuple[dict[str, object], dict[str, object], Verdict], ...]  # (pack, raw response, verdict)
    unknown_pack_ids: int


def evaluate_answers(packs: Iterable[dict[str, object]], responses: Iterable[dict[str, object]]) -> EvaluatedAnswers:
    packs_by_id = {str(pack["pack_id"]): pack for pack in packs}
    answered, unknown = [], 0
    for response in responses:
        pack = packs_by_id.get(str(response.get("pack_id")))
        if pack is None:
            unknown += 1
            continue
        answered.append((pack, response, validate_answer(pack, response)))
    return EvaluatedAnswers(tuple(answered), unknown)
