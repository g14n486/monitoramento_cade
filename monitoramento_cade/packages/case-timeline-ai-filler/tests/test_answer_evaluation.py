import tempfile
from types import SimpleNamespace
import unittest
from pathlib import Path

from case_timeline_ai_filler.reports.agreement import cohen_kappa, pairwise_agreement
from case_timeline_ai_filler.reports.answer_labels import NO_FACT, REJECTED_LABEL, answer_label, gold_label, producer_of_proposal
from case_timeline_ai_filler.reports.gold_file import GOLD_COLUMNS, GoldFileError, eligible_items, read_gold, write_gold_template
from case_timeline_ai_filler.reports.gold_scores import exact_mcnemar_p, paired_comparisons, score_against_gold, wilson_interval


def proposal(source_ref: str, answer=None, status="valida", model="haiku", prompt_version="3", case="08700.000001/2026-00", variable="rito", stale=False):
    return {"case_number": case, "variable": variable, "source_ref": source_ref, "status": status, "answer": answer, "model": model, "effort": "",
            "prompt_version": prompt_version, "stale": stale}


class LabelTests(unittest.TestCase):
    def test_a_fact_is_labelled_by_its_fields_in_a_fixed_order_and_anything_else_by_what_happened(self) -> None:
        self.assertEqual(answer_label(proposal("d1", {"rito": "ordinario", "autor": "superintendencia_geral"})), "rito=ordinario")  # only what rito decides
        self.assertEqual(answer_label(proposal("d1", {"complexo": "sim", "base": "x"}, variable="complexidade")), "base=x|complexo=sim")
        self.assertEqual(answer_label(proposal("d1", None, status="sem_resposta")), NO_FACT)
        self.assertEqual(answer_label(proposal("d1", None, status="rejeitada")), REJECTED_LABEL)

    def test_only_the_fields_the_model_decides_are_compared_and_their_spelling_is_normalized(self) -> None:
        cnae = proposal("protocol:1#cnae", {"cnae": "4711-3/02", "parte": "Empresa A S.A.", "papel": "principal"}, variable="cnae_dono")
        self.assertEqual(answer_label(cnae), "papel=principal|parte=empresa a s.a.")
        self.assertEqual(gold_label("cnae_dono", "parte = EMPRESA A S.A. | papel=principal"), answer_label(cnae))
        self.assertEqual(gold_label("rito", "rito=ordinario"), answer_label(proposal("d1", {"rito": "ordinario"})))

    def test_a_field_the_question_does_not_decide_is_an_error_in_the_gold_standard(self) -> None:
        with self.assertRaisesRegex(ValueError, "parte, papel"):
            gold_label("cnae_dono", "cnae=4711-3/02")

    def test_the_producer_is_the_model_and_the_prompt_version_with_its_protocol(self) -> None:
        self.assertEqual(producer_of_proposal(proposal("d1", model="haiku", prompt_version="3/p2")), "haiku · v3/p2")


class AgreementTests(unittest.TestCase):
    def test_cohen_kappa_discounts_the_agreement_expected_by_chance(self) -> None:
        self.assertAlmostEqual(cohen_kappa(["x", "x", "y", "y"], ["x", "y", "y", "y"]), 0.5)
        self.assertEqual(cohen_kappa(["x", "y"], ["x", "y"]), 1.0)

    def test_every_pair_of_producers_is_compared_only_on_the_items_both_answered_and_stale_answers_are_left_out(self) -> None:
        proposals = [proposal("d1", {"rito": "ordinario"}), proposal("d2", None, status="sem_resposta"), proposal("d3", {"rito": "sumario"}),
                     proposal("d1", {"rito": "ordinario"}, model="sonnet"), proposal("d2", {"rito": "sumario"}, model="sonnet"),
                     proposal("d3", {"rito": "sumario"}, model="sonnet", stale=True)]
        (pair,) = pairwise_agreement(proposals)
        self.assertEqual((pair["produtor_a"], pair["produtor_b"], pair["itens"], pair["concordancia"]), ("haiku · v3", "sonnet · v3", 2, 0.5))
        self.assertEqual(pair["divergencias"][0]["fonte"], "d2")


class GoldFileTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "gabarito.csv"

    def test_the_template_is_a_fixed_sample_of_the_eligible_items_naming_the_fields_to_answer_and_no_model_answer(self) -> None:
        items = [("08700.000001/2026-00", "rito", f"d{n}") for n in range(10)]
        written = write_gold_template(self.path, items, sample_size=4, seed=7)
        self.assertEqual(written, write_gold_template(Path(str(self.path) + ".2"), items, sample_size=4, seed=7))
        self.assertEqual(len(written), 4)
        lines = self.path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[0], ";".join(GOLD_COLUMNS))
        self.assertTrue(all(line.endswith(";rito: sumario | ordinario;;") for line in lines[1:]))

    def test_the_eligible_items_include_those_skipped_for_lack_of_a_segment_or_a_text_but_not_those_a_rule_already_read(self) -> None:
        pack = {"case": {"number": "c"}, "variable": "rito", "document": {"source_ref": "protocol:1"}}
        skipped = [SimpleNamespace(case_number="c", variable="rito", source_ref=f"protocol:{n}", reason=reason)
                   for n, reason in ((2, "sem_trecho_do_assunto"), (3, "texto_nao_lido:sem_texto"), (4, "ja_lido_por_regra"))]
        self.assertEqual(eligible_items([pack], skipped), [("c", "rito", "protocol:1"), ("c", "rito", "protocol:2"), ("c", "rito", "protocol:3")])

    def test_the_answers_a_person_wrote_are_read_as_labels_and_blank_lines_are_left_for_later(self) -> None:
        self.path.write_text(";".join(GOLD_COLUMNS) + "\n08700.000001/2026-00;rito;d1;;rito = ordinario;\n08700.000001/2026-00;rito;d2;;sem_fato;\n"
                             "08700.000001/2026-00;rito;d3;;;\n", encoding="utf-8")
        self.assertEqual(read_gold(self.path), {("08700.000001/2026-00", "rito", "d1"): "rito=ordinario", ("08700.000001/2026-00", "rito", "d2"): NO_FACT})

    def test_an_answer_that_is_not_field_equals_value_is_an_error_naming_the_line(self) -> None:
        self.path.write_text(";".join(GOLD_COLUMNS) + "\n08700.000001/2026-00;rito;d1;;ordinario;\n", encoding="utf-8")
        with self.assertRaisesRegex(GoldFileError, "linha 2"):
            read_gold(self.path)


class GoldScoreTests(unittest.TestCase):
    def test_each_producer_gets_accuracy_precision_recall_and_its_two_kinds_of_error(self) -> None:
        gold = {("08700.000001/2026-00", "rito", f"d{n}"): label for n, label in
                enumerate(["rito=ordinario", "rito=ordinario", "rito=sumario", NO_FACT, NO_FACT])}
        proposals = [proposal("d0", {"rito": "ordinario"}), proposal("d1", None, status="sem_resposta"), proposal("d2", {"rito": "ordinario"}),
                     proposal("d3", {"rito": "sumario"}), proposal("d4", None, status="sem_resposta")]
        (score,) = score_against_gold(proposals, gold)
        self.assertEqual((score["itens"], score["acertos"]), (5, 2))
        self.assertAlmostEqual(score["precisao_dos_fatos"], 1 / 3)  # of 3 facts given, 1 is right
        self.assertAlmostEqual(score["recall_dos_fatos"], 1 / 3)  # of 3 facts in the gold standard, 1 found
        self.assertEqual((score["abstencoes_indevidas"], score["fatos_sem_base"], score["fatos_trocados"]), (1, 1, 1))
        self.assertAlmostEqual(score["recall_dos_fatos_no_gabarito"], 1 / 3)
        low, high = score["acuracia_ic95"]
        self.assertLess(low, 0.4)
        self.assertGreater(high, 0.4)

    def test_a_fact_of_the_gold_standard_that_got_no_pack_counts_against_the_recall_over_the_whole_gold_standard(self) -> None:
        gold = {("08700.000001/2026-00", "rito", "d0"): "rito=ordinario", ("08700.000001/2026-00", "rito", "sem_pacote"): "rito=sumario"}
        (score,) = score_against_gold([proposal("d0", {"rito": "ordinario"})], gold)
        self.assertEqual((score["recall_dos_fatos"], score["recall_dos_fatos_no_gabarito"]), (1.0, 0.5))

    def test_two_producers_are_compared_on_the_items_where_only_one_of_them_is_right(self) -> None:
        gold = {("08700.000001/2026-00", "rito", f"d{n}"): "rito=ordinario" for n in range(6)}
        proposals = [proposal(f"d{n}", {"rito": "ordinario"}, prompt_version="3/p2") for n in range(6)]
        proposals += [proposal(f"d{n}", {"rito": "ordinario" if n < 2 else "sumario"}) for n in range(6)]
        (comparison,) = paired_comparisons(proposals, gold)
        self.assertEqual((comparison["itens"], comparison["so_a_acerta"], comparison["so_b_acerta"]), (6, 0, 4))
        self.assertAlmostEqual(comparison["p_valor_mcnemar"], 0.125)  # 4 to 0 is still compatible with chance

    def test_the_exact_mcnemar_test_is_one_when_there_is_no_discordance_and_small_when_it_is_lopsided(self) -> None:
        self.assertEqual(exact_mcnemar_p(0, 0), 1.0)
        self.assertLess(exact_mcnemar_p(0, 10), 0.01)

    def test_the_wilson_interval_stays_inside_zero_and_one_even_with_few_items(self) -> None:
        low, high = wilson_interval(5, 5)
        self.assertTrue(0 < low < 1 and high == 1.0)
        self.assertEqual(wilson_interval(0, 0), (0.0, 1.0))


if __name__ == "__main__":
    unittest.main()
