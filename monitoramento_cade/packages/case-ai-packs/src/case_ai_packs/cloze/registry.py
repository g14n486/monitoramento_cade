"""Every fill-in-the-blanks question, by the variable its packs carry: the answers are checked and derived by the question that asked."""

from case_ai_packs.cloze.blanks import ClozeQuestion
from case_ai_packs.cloze.item_questions import ITEM_QUESTIONS
from case_ai_packs.cloze.questions.rite import RiteQuestion

CLOZE_QUESTIONS: dict[str, ClozeQuestion] = {question.variable: question
                                             for question in (RiteQuestion(), *(asked for asked, _ in ITEM_QUESTIONS.values()))}
