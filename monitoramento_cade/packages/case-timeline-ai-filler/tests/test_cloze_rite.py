import unittest

from test_case_timeline_ai_filler import FORMATTED, NUMBER, AiFillerDatabaseTestCase

from case_timeline_ai_filler.answers.answer_import import evaluate_answers
from case_timeline_ai_filler.answers.answer_validation import NO_ANSWER, REJECTED, VALID
from case_timeline_ai_filler.answers.producer import Producer
from case_timeline_ai_filler.cloze.blanks import NOT_STATED
from case_timeline_ai_filler.packs.pack_builder import CLOZE_FORMAT_NAME, build_packs
from case_timeline_ai_filler.storage.proposal_storage import promote, save_verdict
from case_timeline_builder.domain.dictionaries import Dictionaries, SearchTopic
from case_timeline_builder.storage.entry_storage import list_rows

TOPICS = Dictionaries(topics=(SearchTopic("rito_ordinario", ("rito ordinário",)),))


class RiteClozeTests(AiFillerDatabaseTestCase):
    def cloze_packs(self):
        return build_packs(self.connection, TOPICS, self.reader(), normalized_number=NUMBER, variable="rito", pack_format=CLOZE_FORMAT_NAME).packs

    def judge(self, autor="superintendencia_geral", acao="adota", rito="ordinario", provas=("F2",)):
        (pack,) = self.cloze_packs()
        response = {"pack_id": pack["pack_id"], "answer": {"autor": autor, "acao": acao, "rito": rito}, "provas": list(provas)}
        ((_, _, verdict),) = evaluate_answers([pack], [response]).answered
        return pack, verdict

    def test_the_rite_is_asked_as_blanks_over_the_segments_that_mention_it_with_the_known_facts_given(self) -> None:
        (pack,) = self.cloze_packs()
        self.assertEqual((pack["variable"], pack["prompt_version"], pack["format"]), ("rito", "4", "lacunas"))
        self.assertEqual(set(pack["lacunas"]), {"autor", "acao", "rito"})
        self.assertTrue(any("rito ordinário" in s["texto"] for s in pack["trechos"]))
        self.assertIn("não vale para a data do documento", pack["dados"]["tipo_no_sei_hoje"])
        self.assertEqual(pack["dados"]["documento"]["titulo"], "Despacho SG 7")

    def test_the_pages_format_stays_the_default_so_both_versions_can_be_compared(self) -> None:
        (pack,) = self.packs().packs
        self.assertEqual((pack["prompt_version"], "format" in pack), ("2", False))

    def test_an_adoption_by_the_sg_becomes_the_rite_value_that_promote_records(self) -> None:
        pack, verdict = self.judge()
        self.assertEqual((verdict.status, verdict.answer, verdict.page), (VALID, {"rito": "ordinario"}, 2))
        save_verdict(self.connection, pack, verdict, Producer("claude-haiku-5-5", "claude-haiku-5-5"))
        promote(self.connection, NUMBER, str(pack["pack_id"]), "revisor")
        (row,) = [r for r in list_rows(self.connection, normalized_number=NUMBER, variable="rito") if r["source_ref"] == "protocol:1000"]
        self.assertEqual(row["case_number"], FORMATTED)
        self.assertEqual(row["value"], {"rito": "ordinario"})

    def test_a_request_of_a_party_or_a_citation_is_no_adoption(self) -> None:
        for autor, acao in (("parte", "pede"), ("superintendencia_geral", "cita_anterior")):
            with self.subTest(acao=acao):
                _, verdict = self.judge(autor=autor, acao=acao)
                self.assertEqual(verdict.status, NO_ANSWER)

    def test_a_party_cannot_adopt_a_rite(self) -> None:
        self.assertEqual(self.judge(autor="parte", acao="adota")[1].status, REJECTED)

    def test_evidence_that_does_not_speak_of_the_rite_is_rejected(self) -> None:
        self.assertEqual(self.judge(provas=("F1",))[1].reason, "a prova não contém o item perguntado")

    def test_not_stated_needs_no_evidence(self) -> None:
        self.assertEqual(self.judge(rito=NOT_STATED, provas=())[1].status, NO_ANSWER)


if __name__ == "__main__":
    unittest.main()
