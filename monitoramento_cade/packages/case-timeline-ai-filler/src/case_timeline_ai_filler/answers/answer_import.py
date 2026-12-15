"""Judging a file of answers against the packs it answers, without touching the database."""

from collections.abc import Iterable
from dataclasses import dataclass

from case_timeline_ai_filler.answers.answer_validation import Verdict, validate_answer
from case_timeline_ai_filler.cloze.cloze_pack import is_cloze_pack
from case_timeline_ai_filler.cloze.registry import CLOZE_QUESTIONS
from case_timeline_ai_filler.cloze.validation import validate_cloze_answer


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
        answered.append((pack, response, judge_answer(pack, response)))
    return EvaluatedAnswers(tuple(answered), unknown)


def judge_answer(pack: dict[str, object], response: dict[str, object]) -> Verdict:
    """A fill-in-the-blanks pack is judged by the question that asked it; any other pack by its answer schema and literal quote."""
    return validate_cloze_answer(pack, response, CLOZE_QUESTIONS) if is_cloze_pack(pack) else validate_answer(pack, response)
