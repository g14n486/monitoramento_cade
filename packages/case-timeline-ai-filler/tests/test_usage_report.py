import json
import tempfile
import unittest
from pathlib import Path

from case_timeline_ai_filler.answers.answer_validation import NO_ANSWER, REJECTED, VALID, Verdict
from case_timeline_ai_filler.packs.pack_builder import PackBatch, Skipped
from case_timeline_ai_filler.reports.report_files import write_report
from case_timeline_ai_filler.reports.report_markdown import render_markdown
from case_timeline_ai_filler.reports.usage_report import build_answer_report, build_export_report


def make_pack(pack_id, variable, document="100", pages=((1, "a" * 400), (3, "b" * 400)), pages_total=3, truncated=False):
    return {"pack_id": pack_id, "variable": variable, "instructions": "i" * 200, "question": "q" * 100, "answer_schema": {"campo": ["x", "y"]},
            "case": {"number": "08700.000001/2026-00", "parties": ["Empresa A"], "state_at_document_date": {}},
            "document": {"sei_document_id": document, "title": "Despacho", "kind": "despacho", "pages_total": pages_total},
            "pages": [{"page": n, "text": t} for n, t in pages], "truncated": truncated}


def export_report(packs, skipped=(), seconds=1.5):
    return build_export_report(PackBatch(tuple(packs), tuple(skipped)), seconds)


class ExportReportTests(unittest.TestCase):
    def test_every_figure_is_labelled_as_an_estimate_and_never_as_measured_usage(self) -> None:
        report = export_report([make_pack("p1", "rito")])
        self.assertIn("estimad", report["aviso"])
        self.assertIn("não é uso medido", report["aviso"])

    def test_tokens_are_estimated_from_the_whole_pack_not_only_the_page_text(self) -> None:
        report = export_report([make_pack("p1", "rito")])
        total = report["total"]
        self.assertEqual(total["caracteres_das_paginas"], 800)
        self.assertGreater(total["tokens_estimados_de_entrada"], 800 // 4)

    def test_each_variable_shows_pages_sent_against_pages_available(self) -> None:
        (rito,) = export_report([make_pack("p1", "rito"), make_pack("p2", "rito", document="200")])["por_variavel"]
        self.assertEqual((rito["variavel"], rito["pacotes"], rito["paginas_enviadas"], rito["paginas_disponiveis"], rito["documentos"]), ("rito", 2, 4, 6, 2))

    def test_the_largest_packs_come_first(self) -> None:
        big = make_pack("big", "rito", pages=((1, "x" * 5000),))
        report = export_report([make_pack("small", "rito"), big])
        self.assertEqual(report["maiores_pacotes"][0]["pack_id"], "big")

    def test_a_page_sent_for_two_variables_is_counted_as_repeated_text(self) -> None:
        repeated = export_report([make_pack("p1", "rito"), make_pack("p2", "complexidade")])["repeticao"]
        self.assertEqual((repeated["paginas_repetidas"], repeated["caracteres_repetidos"]), (2, 800))

    def test_different_documents_do_not_repeat_each_other(self) -> None:
        repeated = export_report([make_pack("p1", "rito"), make_pack("p2", "rito", document="200")])["repeticao"]
        self.assertEqual(repeated["paginas_repetidas"], 0)

    def test_rows_without_a_pack_are_counted_by_reason(self) -> None:
        skipped = [Skipped("c", "representadas", "protocol:1", "sem_arquivo_baixado"), Skipped("c", "representadas", "protocol:2", "sem_arquivo_baixado")]
        self.assertEqual(export_report([make_pack("p1", "rito")], skipped)["sem_pacote"], {"sem_arquivo_baixado": 2})

    def test_bottlenecks_name_the_cause_and_the_stage_that_owns_it(self) -> None:
        skipped = [Skipped("c", "representadas", "protocol:1", "sem_arquivo_baixado")]
        bottlenecks = export_report([make_pack("p1", "rito", truncated=True)], skipped)["gargalos"]
        self.assertEqual([b["causa"] for b in bottlenecks][:2], ["sem_arquivo_baixado", "pacotes_truncados"])
        self.assertEqual(bottlenecks[0]["etapa"], "coleta")

    def test_a_rule_that_already_read_a_document_is_a_saving_not_a_bottleneck(self) -> None:
        skipped = [Skipped("c", "rito", "protocol:1", "ja_lido_por_regra")]
        report = export_report([make_pack("p1", "rito")], skipped)
        self.assertNotIn("ja_lido_por_regra", [b["causa"] for b in report["gargalos"]])
        self.assertEqual(report["sem_pacote"], {"ja_lido_por_regra": 1})

    def test_the_time_to_build_the_packs_is_reported(self) -> None:
        self.assertEqual(export_report([make_pack("p1", "rito")], seconds=2.345)["segundos_para_montar"], 2.35)


class AnswerReportTests(unittest.TestCase):
    PACKS = [make_pack("p1", "rito"), make_pack("p2", "rito", document="200"), make_pack("p3", "complexidade")]

    def report(self):
        answered = [(self.PACKS[0], {"answer": {"campo": "x"}, "quote": "q" * 30, "page": 1}, Verdict(VALID)),
                    (self.PACKS[1], {"answer": None, "reason": "não afirma"}, Verdict(NO_ANSWER, "não afirma")),
                    (self.PACKS[2], {"answer": {"campo": "z"}, "quote": "q", "page": 1}, Verdict(REJECTED, "campo"))]
        return build_answer_report(self.PACKS, answered)

    def test_counts_by_status_and_the_yield_of_valid_answers(self) -> None:
        report = self.report()
        self.assertEqual(report["por_status"], {"valida": 1, "sem_resposta": 1, "rejeitada": 1})
        self.assertEqual(report["rendimento"], round(1 / 3, 2))

    def test_the_yield_is_split_by_variable(self) -> None:
        by_variable = {v["variavel"]: v for v in self.report()["por_variavel"]}
        self.assertEqual((by_variable["rito"]["validas"], by_variable["rito"]["respostas"]), (1, 2))

    def test_the_cost_of_one_valid_answer_is_the_input_and_output_of_all_answers_over_the_valid_ones(self) -> None:
        report = self.report()
        self.assertEqual(report["tokens_estimados_por_resposta_valida"], report["tokens_estimados_de_entrada"] + report["tokens_estimados_de_saida"])

    def test_no_valid_answer_leaves_the_cost_per_answer_unknown_and_not_zero(self) -> None:
        report = build_answer_report(self.PACKS[:1], [(self.PACKS[0], {"answer": None}, Verdict(NO_ANSWER))])
        self.assertIsNone(report["tokens_estimados_por_resposta_valida"])

    def test_rejections_are_listed_with_their_reason_so_the_prompt_can_be_improved(self) -> None:
        self.assertEqual(self.report()["motivos_de_rejeicao"], {"campo": 1})


class ReportFilesTests(unittest.TestCase):
    def test_the_report_is_written_as_json_and_as_readable_markdown(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            report = export_report([make_pack("p1", "rito")])
            write_report(Path(directory) / "packs", report)
            self.assertEqual(json.loads((Path(directory) / "packs.report.json").read_text())["total"], report["total"])
            markdown = (Path(directory) / "packs.report.md").read_text()
            self.assertEqual(markdown, render_markdown(report))
            self.assertIn("estimad", markdown)


if __name__ == "__main__":
    unittest.main()
