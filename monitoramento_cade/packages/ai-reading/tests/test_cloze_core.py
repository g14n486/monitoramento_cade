import unittest

from ai_reading.answers.validation import NO_ANSWER, REJECTED, VALID
from ai_reading.cloze.blanks import NOT_STATED, Blank, ClozeSpec, Derivation, PackTarget
from ai_reading.cloze.pack import build_cloze_pack, is_cloze_pack
from document_text.segments import Segment, segment_pages, segments_around
from ai_reading.cloze.validation import validate_cloze_answer

PAGES = ("Parecer nº 11/2026.\n\nA Empresa A S.A. atua no varejo. Seu CNAE principal é 47.11-3-02.\n\nBrasília, 1º de maio.",
         "CNPJ        CNAE\n00.000.000/0001-00   4711-3/02\n00.000.000/0002-00   6110-8/01")


class HorseLegs:
    """'O cavalo tem ___ patas': the smallest question, so the engine is tested apart from any real one."""

    variable = "patas"
    prompt_version = "teste-1"

    def derive(self, values: dict[str, str], candidate: dict[str, object]) -> Derivation:
        if values["patas"] == NOT_STATED:
            return Derivation(None, "o texto não diz")
        return Derivation({"animal": candidate["animal"], "patas": values["patas"]})

    def incompatibility(self, values: dict[str, str]) -> str:
        return "um cavalo não é ave" if values["classe"] == "ave" and values["patas"] == "4" else ""


QUESTIONS = {"patas": HorseLegs()}
SEGMENTS = (Segment(1, "O cavalo tem quatro patas, 4 ao todo."), Segment(1, "A galinha tem duas."))


def horse_pack(segments=SEGMENTS) -> dict[str, object]:
    spec = ClozeSpec(statement="O cavalo tem {patas} patas e é um {classe}.",
                     blanks=(Blank("patas", ("2", "4")), Blank("classe", ("mamifero", "ave"))),
                     known={"animal": "cavalo"}, candidate={"animal": "cavalo"}, anchors=("4",))
    target = PackTarget("08700.000001/2026-00", "protocol:1000#animal:cavalo", {"sei_document_id": "1000", "title": "Bestiário"}, "sha-1", "logic-1")
    return build_cloze_pack(HorseLegs(), target, spec, segments)


def answer(patas="4", classe="mamifero", provas=("F1",)) -> dict[str, object]:
    return {"answer": {"patas": patas, "classe": classe}, "provas": list(provas)}


class SegmentTests(unittest.TestCase):
    def test_prose_is_split_into_sentences_and_tables_into_lines_each_with_its_page(self) -> None:
        segments = segment_pages(PAGES)
        self.assertIn(Segment(1, "Seu CNAE principal é 47.11-3-02."), segments)
        self.assertIn(Segment(2, "00.000.000/0001-00   4711-3/02"), segments)

    def test_the_window_keeps_the_matching_segments_and_their_neighbours_in_order(self) -> None:
        segments = segment_pages(PAGES)
        window = segments_around(segments, lambda s: "47.11" in s.text, radius=1)
        self.assertEqual([s.text for s in window], ["A Empresa A S.A. atua no varejo.", "Seu CNAE principal é 47.11-3-02.", "Brasília, 1º de maio."])


class ClozePackTests(unittest.TestCase):
    def test_the_pack_numbers_the_segments_fills_the_known_data_and_carries_its_own_closed_schema(self) -> None:
        pack = horse_pack()
        self.assertTrue(is_cloze_pack(pack))
        self.assertEqual(pack["enunciado"], "O cavalo tem [patas] patas e é um [classe].")
        self.assertEqual(pack["trechos"], [{"id": "F1", "pagina": 1, "texto": SEGMENTS[0].text}, {"id": "F2", "pagina": 1, "texto": SEGMENTS[1].text}])
        blanks = pack["response_schema"]["properties"]["answer"]["properties"]
        self.assertEqual(blanks["patas"]["enum"], ["2", "4", NOT_STATED])
        self.assertEqual(pack["response_schema"]["properties"]["provas"]["items"]["enum"], ["F1", "F2"])
        self.assertEqual((pack["case"]["number"], pack["document"]["source_ref"], pack["document"]["sha256"]),
                         ("08700.000001/2026-00", "protocol:1000#animal:cavalo", "sha-1"))

    def test_the_pack_id_changes_with_the_options_offered(self) -> None:
        self.assertNotEqual(horse_pack()["pack_id"], horse_pack(SEGMENTS[:1])["pack_id"])


class ClozeValidationTests(unittest.TestCase):
    def validate(self, response):
        return validate_cloze_answer(horse_pack(), response, QUESTIONS)

    def test_a_filled_answer_with_anchored_evidence_becomes_the_row_and_the_cited_text(self) -> None:
        verdict = self.validate(answer())
        self.assertEqual((verdict.status, verdict.answer, verdict.page), (VALID, {"animal": "cavalo", "patas": "4"}, 1))
        self.assertEqual(verdict.quote, SEGMENTS[0].text)
        self.assertEqual(verdict.context, "O cavalo tem 4 patas e é um mamifero.")  # the statement as the picks fill it

    def test_not_stated_is_a_normal_answer_that_yields_no_fact(self) -> None:
        verdict = self.validate(answer(patas=NOT_STATED, provas=()))
        self.assertEqual(verdict.status, NO_ANSWER)
        self.assertIn("o texto não diz", verdict.reason)

    def test_values_outside_the_options_unknown_segments_and_missing_blanks_are_rejected(self) -> None:
        for response, problem in ((answer(patas="3"), "patas"), (answer(provas=("F9",)), "F9"),
                                  ({"answer": {"patas": "4"}, "provas": ["F1"]}, "classe"), ({"answer": None}, "formato")):
            with self.subTest(problem=problem):
                verdict = self.validate(response)
                self.assertEqual(verdict.status, REJECTED)
                self.assertIn(problem, verdict.reason)

    def test_a_fact_without_evidence_or_with_evidence_that_does_not_hold_the_candidate_is_rejected(self) -> None:
        self.assertIn("prova", self.validate(answer(provas=())).reason)
        self.assertIn("não contém", self.validate(answer(provas=("F2",))).reason)

    def test_an_impossible_combination_is_rejected_by_the_question(self) -> None:
        verdict = self.validate(answer(classe="ave"))
        self.assertEqual((verdict.status, verdict.reason), (REJECTED, "um cavalo não é ave"))


if __name__ == "__main__":
    unittest.main()
