import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from ai_reading.cli import main
from ai_reading.runner.model_call import CallResult, answer_json_schema, call_model, command_for, parse_cli_output, prompt_for
from ai_reading.runner.run import read_jsonl, run_packs
from ai_reading.runner.settings import DEFAULT_RUNNER_SETTINGS, load_runner_settings
from run_toolkit.exceptions import ConfigurationError


def pack(pack_id: str, variable: str = "rito") -> dict:
    return {"pack_id": pack_id, "variable": variable, "instructions": "Responda.", "question": "Qual rito?", "answer_schema": {"rito": ["sumario", "ordinario"]},
            "case": {"number": "08700.000001/2026-00"}, "pages": [{"page": 1, "text": "rito ordinário"}], "truncated": False}


def write_packs(root: Path, packs: list[dict]) -> Path:
    path = root / "packs.jsonl"
    path.write_text("".join(json.dumps(p) + "\n" for p in packs), encoding="utf-8")
    return path


class RunnerTests(unittest.TestCase):
    def test_answers_are_appended_and_a_second_run_resumes_where_the_first_stopped(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            packs, answers = write_packs(root, [pack("a"), pack("b"), pack("c")]), root / "answers.jsonl"
            calls: list[str] = []

            def failing_on_b(p, model, workdir, effort):
                calls.append(p["pack_id"])
                if p["pack_id"] == "b":
                    return CallResult(None, {"input_tokens": 5}, 0.0, "error_during_execution: limite de uso atingido")
                return CallResult({"answer": {"rito": "ordinario"}, "quote": "rito ordinário", "page": 1, "reason": ""}, {"input_tokens": 10}, 0.001)
            first = run_packs(packs, answers, model="m", workers=1, caller=failing_on_b)
            self.assertIn("limite de uso", first["metrics"]["parou_por"])
            self.assertEqual([a["pack_id"] for a in read_jsonl(answers)], ["a"])
            self.assertEqual(first["metrics"]["uso_medido"]["input_tokens"], 15)
            second = run_packs(packs, answers, model="m", workers=2, caller=lambda p, m, w, e: CallResult({"answer": None, "reason": "não diz"}))
            self.assertEqual((second["metrics"]["respondidos"], second["metrics"]["sem_resposta"], second["metrics"]["parou_por"]), (2, 2, "concluido"))
            self.assertEqual(sorted(a["pack_id"] for a in read_jsonl(answers)), ["a", "b", "c"])
            self.assertTrue((root / "answers.jsonl.runner.json").exists())


    def test_each_answer_records_the_exact_model_the_effort_and_the_runner_and_the_effort_reaches_the_call(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            efforts: list[str] = []

            def fake_call(p, model, workdir, effort):
                efforts.append(effort)
                return CallResult({"answer": None, "reason": "não diz"})
            run_packs(write_packs(root, [pack("a")]), root / "answers.jsonl", model="claude-haiku-5-5", effort="low", caller=fake_call)
            (answer,) = read_jsonl(root / "answers.jsonl")
            record = json.loads((root / "answers.jsonl.runner.json").read_text(encoding="utf-8"))
        self.assertEqual((answer["model"], answer["effort"], efforts), ("claude-haiku-5-5", "low", ["low"]))
        self.assertTrue(str(answer["runner"]).startswith("ai-reading "))
        self.assertIsInstance(answer["code_modified"], bool)  # which code asked the question travels with the answer, like the model
        self.assertEqual((record["git_commit"], record["code_modified"]), (answer["git_commit"], answer["code_modified"]))
        self.assertEqual((record["effort"], record["runner"]), ("low", answer["runner"]))


class RunnerSettingsTests(unittest.TestCase):
    def read(self, text: str):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"
            path.write_text(text, encoding="utf-8")
            return load_runner_settings(path)

    def test_without_the_section_the_defaults_apply(self) -> None:
        self.assertEqual(self.read('[paths]\ndata = "x"\n'), DEFAULT_RUNNER_SETTINGS)

    def test_the_section_sets_model_effort_and_workers(self) -> None:
        settings = self.read('[ai_runner]\nmodel = "claude-sonnet-5-5"\neffort = "low"\nworkers = 2\n')
        self.assertEqual((settings.model, settings.effort, settings.workers), ("claude-sonnet-5-5", "low", 2))

    def test_a_key_left_out_keeps_its_default(self) -> None:
        settings = self.read('[ai_runner]\nworkers = 5\n')
        self.assertEqual((settings.model, settings.effort, settings.workers), (DEFAULT_RUNNER_SETTINGS.model, DEFAULT_RUNNER_SETTINGS.effort, 5))

    def test_an_unknown_effort_or_a_non_positive_worker_count_is_refused(self) -> None:
        for text in ('[ai_runner]\neffort = "maximo"\n', '[ai_runner]\nworkers = 0\n', '[ai_runner]\nmodel = ""\n', '[ai_runner]\nmodelo = "x"\n'):
            with self.assertRaises(ConfigurationError, msg=text):
                self.read(text)


class ModelCallTests(unittest.TestCase):
    def test_the_schema_closes_the_values_and_lets_the_answer_be_null(self) -> None:
        schema = answer_json_schema({"funcao": ["precedente_de_merito", "indeterminado"], "representadas": "lista de nomes de partes do caso"})
        answer = schema["properties"]["answer"]["anyOf"][0]
        self.assertEqual(answer["properties"]["funcao"]["enum"], ["precedente_de_merito", "indeterminado"])
        self.assertEqual(answer["properties"]["representadas"]["type"], "array")
        self.assertEqual(schema["properties"]["answer"]["anyOf"][1], {"type": "null"})
        self.assertEqual(schema["required"], ["answer", "quote", "page", "contexto", "reason"])  # the proof and what it shows

    def test_a_fill_in_the_blanks_pack_is_asked_with_its_own_schema_and_shows_only_the_statement_blanks_data_and_segments(self) -> None:
        schema = {"type": "object", "properties": {"answer": {"type": "object"}, "provas": {"type": "array"}}}
        cloze = {"pack_id": "c", "format": "lacunas", "variable": "patas", "instructions": "Complete.", "enunciado": "O cavalo tem [patas] patas.",
                 "lacunas": {"patas": {"opcoes": ["2", "4", "nao_afirma"]}}, "dados": {"animal": "cavalo"}, "trechos": [{"id": "F1", "pagina": 1, "texto": "4 patas"}],
                 "candidato": {"animal": "cavalo"}, "pages": [{"page": 1, "text": "4 patas"}], "response_schema": schema}
        command = command_for(cloze, "m")
        self.assertEqual(json.loads(command[command.index("--json-schema") + 1]), schema)
        shown = json.loads(prompt_for(cloze).split("\n\n", 1)[1])
        self.assertEqual(set(shown), {"variable", "enunciado", "lacunas", "dados", "trechos"})
        self.assertNotIn("'question'", prompt_for(cloze))  # a blanks pack has an enunciado, not a question

    def test_the_call_runs_without_tools_settings_or_saved_session(self) -> None:
        command = command_for(pack("a"), "claude-haiku-5-5")
        for flag in ("--no-session-persistence", "--strict-mcp-config", "--json-schema"):
            self.assertIn(flag, command)
        self.assertEqual(command[command.index("--tools") + 1], "")
        self.assertEqual(command[command.index("--model") + 1], "claude-haiku-5-5")

    def test_the_structured_output_and_the_measured_usage_are_read(self) -> None:
        stdout = json.dumps({"subtype": "success", "is_error": False, "structured_output": {"answer": None, "quote": "", "page": 0, "reason": "x"},
                             "usage": {"input_tokens": 3, "output_tokens": 7}, "total_cost_usd": 0.0002})
        result = parse_cli_output(0, stdout, "")
        self.assertEqual((result.response["reason"], result.usage["output_tokens"], result.error), ("x", 7, ""))

    def test_a_failed_call_is_an_error_that_stops_the_run(self) -> None:
        self.assertTrue(parse_cli_output(1, json.dumps({"subtype": "error_during_execution", "is_error": True, "result": "limit"}), "").error)
        self.assertTrue(parse_cli_output(1, "Claude AI usage limit reached", "").error)

    def test_a_missing_cli_or_a_timeout_is_an_error(self) -> None:
        def raising(*args, **kwargs):
            raise subprocess.TimeoutExpired("claude", 1)
        self.assertIn("TimeoutExpired", call_model(pack("a"), "m", ".", run=raising).error)


class RunnerCommandLineTests(unittest.TestCase):
    def test_pending_answers_from_the_files_without_opening_or_creating_the_base(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "config.toml"
            config.write_text('[paths]\ndata = "data"\ncache = "cache"\nlogs = "logs"\ndict = "dict"\n', encoding="utf-8")
            packs, answers = root / "packs.jsonl", root / "answers.jsonl"
            packs.write_text(json.dumps({"pack_id": "p1", "variable": "rito"}) + "\n", encoding="utf-8")
            answers.write_text("", encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                status = main(["pending", "--config", str(config), "--packs", str(packs), "--answers", str(answers)])
            self.assertEqual(status, 0)
            self.assertEqual(json.loads(output.getvalue()), {"pendentes": 1, "por_variavel": {"rito": 1}})
            self.assertFalse((root / "data" / "cade.sqlite3").exists())
