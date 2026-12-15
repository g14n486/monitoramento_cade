import unittest

from case_timeline_ai_filler.answers.answer_import import evaluate_answers
from case_timeline_ai_filler.answers.answer_validation import NO_ANSWER, VALID

PAGE = "Pelo exposto, esta SG entende que a presente Operação deve ser analisada sob o rito ordinário."
PACK = {"pack_id": "p1", "variable": "rito", "case": {"parties": []}, "pages": [{"page": 1, "text": PAGE}]}


class EvaluateAnswersTests(unittest.TestCase):
    def test_each_answer_is_judged_against_its_own_pack(self) -> None:
        good = {"pack_id": "p1", "answer": {"rito": "ordinario"}, "quote": "deve ser analisada sob o rito ordinário", "page": 1}
        evaluated = evaluate_answers([PACK], [good])
        self.assertEqual([verdict.status for _, _, verdict in evaluated.answered], [VALID])

    def test_an_answer_for_a_pack_that_was_never_exported_is_counted_and_not_judged(self) -> None:
        evaluated = evaluate_answers([PACK], [{"pack_id": "other", "answer": None}, {"pack_id": "p1", "answer": None, "reason": "não afirma"}])
        self.assertEqual((len(evaluated.answered), evaluated.unknown_pack_ids), (1, 1))
        self.assertEqual(evaluated.answered[0][2].status, NO_ANSWER)


if __name__ == "__main__":
    unittest.main()
