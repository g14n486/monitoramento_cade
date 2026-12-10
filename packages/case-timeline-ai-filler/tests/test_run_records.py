import json
import tempfile
import unittest
from pathlib import Path

from case_timeline_ai_filler.answers.answer_validation import NO_ANSWER, VALID, Verdict
from case_timeline_ai_filler.reports.combined_runs import consolidate_runs
from case_timeline_ai_filler.packs.pack_builder import PackBatch, Skipped
from case_timeline_ai_filler.reports.run_record import RUN_SCHEMA, answer_run_record, export_run_record, read_run_record, write_run_record
from case_timeline_ai_filler.reports.usage_report import build_export_report
from test_usage_report import make_pack

STARTED = "2026-12-10T10:00:00+00:00"


def an_export(packs, skipped=()):
    return export_run_record(PackBatch(tuple(packs), tuple(skipped)), build_seconds=1.0, started_at=STARTED, packs_file="packs.jsonl")


def an_import(packs, verdicts):
    answered = [(p, {"answer": {"campo": "x"} if v.status == VALID else None}, v) for p, v in zip(packs, verdicts, strict=True)]
    return answer_run_record(packs, answered, started_at=STARTED, seconds=0.5, model="m", packs_file="packs.jsonl", answers_file="answers.jsonl")


class RunRecordTests(unittest.TestCase):
    def test_every_record_has_the_same_envelope_whatever_the_command(self) -> None:
        packs = [make_pack("p1", "rito")]
        for record in (an_export(packs), an_import(packs, [Verdict(NO_ANSWER)])):
            self.assertEqual(set(record), {"schema", "command", "scope", "model", "started_at", "seconds", "files", "metrics"})
            self.assertEqual(record["schema"], RUN_SCHEMA)

    def test_the_scope_lists_the_cases_and_variables_of_the_packs(self) -> None:
        record = an_export([make_pack("p1", "rito"), make_pack("p2", "complexidade")])
        self.assertEqual((record["scope"]["cases"], record["scope"]["variables"]), (["08700.000001/2026-00"], ["complexidade", "rito"]))

    def test_the_metrics_are_the_export_report_and_the_answer_report(self) -> None:
        packs = [make_pack("p1", "rito")]
        self.assertEqual(an_export(packs)["metrics"], build_export_report(PackBatch(tuple(packs), ()), 1.0))
        self.assertEqual(an_import(packs, [Verdict(VALID)])["metrics"]["por_status"], {"valida": 1})

    def test_a_record_survives_being_written_and_read_back(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = write_run_record(Path(directory) / "packs.jsonl", an_export([make_pack("p1", "rito")]))
            self.assertEqual(path.name, "packs.jsonl.run.json")
            self.assertEqual(read_run_record(path)["command"], "export-packs")

    def test_a_file_that_is_not_a_run_record_is_refused_with_the_path(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "x.run.json"
            path.write_text(json.dumps({"schema": "other/1"}))
            with self.assertRaisesRegex(ValueError, "x.run.json"):
                read_run_record(path)


class ConsolidationTests(unittest.TestCase):
    PACKS = [make_pack("p1", "rito"), make_pack("p2", "rito", document="200"), make_pack("p3", "complexidade")]

    ONE_VALID_TWO_EMPTY = (Verdict(VALID), Verdict(NO_ANSWER), Verdict(NO_ANSWER))

    def runs(self, verdicts=ONE_VALID_TWO_EMPTY, skipped=()):
        return [an_export(self.PACKS, skipped), an_import(self.PACKS, list(verdicts))]

    def test_the_cost_of_a_valid_answer_is_taken_from_the_whole_flow(self) -> None:
        report = consolidate_runs(self.runs())
        self.assertEqual(report["execucoes"], 2)
        self.assertEqual(report["respostas"]["por_status"], {"valida": 1, "sem_resposta": 2})
        self.assertIsNotNone(report["respostas"]["tokens_estimados_por_resposta_valida"])

    def test_each_variable_shows_how_many_packs_it_cost_and_how_many_answers_it_gave(self) -> None:
        by_variable = {v["variavel"]: v for v in consolidate_runs(self.runs())["por_variavel"]}
        self.assertEqual((by_variable["rito"]["pacotes"], by_variable["rito"]["respostas"], by_variable["rito"]["validas"]), (2, 2, 1))
        self.assertEqual(by_variable["complexidade"]["rendimento"], 0.0)

    def test_a_variable_that_spent_tokens_and_gave_no_valid_answer_is_a_bottleneck(self) -> None:
        causes = [b["causa"] for b in consolidate_runs(self.runs())["gargalos"]]
        self.assertIn("variavel_sem_resposta_valida:complexidade", causes)
        self.assertNotIn("variavel_sem_resposta_valida:rito", causes)

    def test_bottlenecks_of_the_export_are_carried_over_and_summed(self) -> None:
        skipped = [Skipped("c", "rito", "protocol:1", "sem_arquivo_baixado")]
        merged = consolidate_runs(self.runs(skipped=skipped) + [an_export([make_pack("p9", "rito", document="900")], skipped)])
        (missing,) = [b for b in merged["gargalos"] if b["causa"] == "sem_arquivo_baixado"]
        self.assertEqual(missing["linhas_afetadas"], 2)

    def test_exports_alone_have_no_answers_and_say_so(self) -> None:
        report = consolidate_runs([an_export(self.PACKS)])
        self.assertEqual(report["respostas"]["total"], 0)
        self.assertIsNone(report["respostas"]["rendimento"])

    def test_no_records_is_refused_instead_of_producing_an_empty_report(self) -> None:
        with self.assertRaises(ValueError):
            consolidate_runs([])


if __name__ == "__main__":
    unittest.main()
