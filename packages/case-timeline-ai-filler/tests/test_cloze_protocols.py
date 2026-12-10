"""Protocols 2 and 3 of the blanks packs: evidence before the answer and options shuffled (2), and also no prior hypothesis shown (3)."""

import unittest

from test_case_timeline_ai_filler import NUMBER, AiFillerDatabaseTestCase
from test_cloze_core import QUESTIONS, SEGMENTS, HorseLegs, answer

from case_timeline_ai_filler.answers.answer_validation import VALID
from case_timeline_ai_filler.cloze.blanks import NOT_STATED, Blank, ClozeSpec, PackTarget
from case_timeline_ai_filler.cloze.cloze_pack import build_cloze_pack
from case_timeline_ai_filler.cloze.protocols import BLIND_EVIDENCE_FIRST, EVIDENCE_FIRST, ORIGINAL
from case_timeline_ai_filler.cloze.validation import validate_cloze_answer
from case_timeline_ai_filler.packs.pack_builder import CLOZE_FORMAT_NAME, build_packs
from case_timeline_builder.domain.dictionaries import Dictionaries, SearchTopic

OPTIONS = tuple(f"opcao_{n}" for n in range(8))
SPEC = ClozeSpec(statement="O cavalo tem {patas} patas e é um {classe}.", blanks=(Blank("patas", ("2", "4")), Blank("classe", OPTIONS)),
                 known={"animal": "cavalo"}, priors={"suposto": "mamifero"}, candidate={"animal": "cavalo"}, anchors=("4",))


def pack_for(source_ref: str, protocol):
    target = PackTarget("08700.000001/2026-00", source_ref, {"title": "Bestiário"}, "sha-1", "logic-1")
    return build_cloze_pack(HorseLegs(), target, SPEC, SEGMENTS, protocol)


class ProtocolTests(unittest.TestCase):
    def test_the_original_protocol_shows_the_priors_keeps_the_option_order_and_asks_the_answer_first(self) -> None:
        pack = pack_for("protocol:1#a", ORIGINAL)
        self.assertEqual(pack["dados"], {"animal": "cavalo", "suposto": "mamifero"})
        self.assertEqual(pack["lacunas"]["classe"]["opcoes"], [*OPTIONS, NOT_STATED])
        self.assertEqual(list(pack["response_schema"]["properties"]), ["answer", "provas"])
        self.assertEqual(pack["prompt_version"], "teste-1")

    def test_protocol_two_asks_the_evidence_first_and_still_shows_the_priors(self) -> None:
        pack = pack_for("protocol:1#a", EVIDENCE_FIRST)
        self.assertEqual(pack["dados"], {"animal": "cavalo", "suposto": "mamifero"})
        self.assertEqual(list(pack["response_schema"]["properties"]), ["provas", "answer"])
        self.assertEqual(pack["response_schema"]["required"], ["provas", "answer"])
        self.assertEqual(pack["prompt_version"], "teste-1/p2")

    def test_protocol_three_differs_from_two_only_by_hiding_the_priors(self) -> None:
        blind, seeing = pack_for("protocol:1#a", BLIND_EVIDENCE_FIRST), pack_for("protocol:1#a", EVIDENCE_FIRST)
        self.assertEqual(blind["dados"], {"animal": "cavalo"})
        self.assertEqual((blind["lacunas"], blind["response_schema"]), (seeing["lacunas"], seeing["response_schema"]))
        self.assertEqual(blind["prompt_version"], "teste-1/p3")
        self.assertEqual(len({blind["pack_id"], seeing["pack_id"], pack_for("protocol:1#a", ORIGINAL)["pack_id"]}), 3)

    def test_options_are_shuffled_per_item_the_same_way_every_time_with_not_stated_last(self) -> None:
        first, again, other = (pack_for(ref, BLIND_EVIDENCE_FIRST)["lacunas"]["classe"]["opcoes"] for ref in ("protocol:1#a", "protocol:1#a", "protocol:1#b"))
        self.assertEqual(first, again)
        self.assertEqual(sorted(first[:-1]), sorted(OPTIONS))
        self.assertEqual(first[-1], NOT_STATED)
        self.assertNotEqual(first, other)

    def test_an_answer_to_the_blind_protocol_is_checked_like_any_other(self) -> None:
        pack = pack_for("protocol:1#a", BLIND_EVIDENCE_FIRST)
        verdict = validate_cloze_answer(pack, {**answer(classe="opcao_3"), "pack_id": pack["pack_id"]}, QUESTIONS)
        self.assertEqual(verdict.status, VALID)


class RiteProtocolTests(AiFillerDatabaseTestCase):
    def test_the_blind_rite_pack_does_not_show_the_case_type_today_nor_what_was_proved_before(self) -> None:
        topics = Dictionaries(topics=(SearchTopic("rito_ordinario", ("rito ordinário",)),))
        (pack,) = build_packs(self.connection, topics, self.reader(), normalized_number=NUMBER, variable="rito", pack_format=CLOZE_FORMAT_NAME,
                              cloze_protocol=BLIND_EVIDENCE_FIRST).packs
        self.assertNotIn("tipo_no_sei_hoje", pack["dados"])
        self.assertNotIn("provado_antes_deste_documento", pack["dados"])
        self.assertEqual(pack["dados"]["documento"]["titulo"], "Despacho SG 7")
        self.assertEqual(pack["prompt_version"], "3/p3")


if __name__ == "__main__":
    unittest.main()
