import json
import tempfile
import unittest
from pathlib import Path

from case_timeline_ai_runner.cli_metrics import call_metrics, raw_output
from case_timeline_ai_runner.model_call import CallResult, parse_cli_output, prompt_for
from case_timeline_ai_runner.reading_files import already_read, reading_folder, reading_id, write_reading
from case_timeline_ai_runner.run import run_packs
from run_toolkit.code_version import CodeVersion

# The fields the CLI printed in a test call on 16/12/2026 (plan, 5.8), with made-up numbers.
CLI_OUTPUT = {"type": "result", "subtype": "success", "is_error": False, "result": "{}", "structured_output": {"categoria": "parecer", "descricao": "x"},
              "duration_ms": 4100, "duration_api_ms": 3900, "ttft_ms": 900, "num_turns": 2, "stop_reason": "tool_use", "terminal_reason": "completed",
              "session_id": "s-1", "total_cost_usd": 0.0012,
              "usage": {"input_tokens": 1200, "output_tokens": 380, "cache_creation_input_tokens": 4345, "cache_read_input_tokens": 0,
                        "cache_creation": {"ephemeral_5m_input_tokens": 0, "ephemeral_1h_input_tokens": 4345}, "output_tokens_details": {"thinking_tokens": 60}},
              "modelUsage": {"claude-haiku-5-5": {"outputTokens": 380, "canonicalModel": "claude-haiku-5-5-20261101", "costBasis": "list"}}}
PACK = {"pack_id": "abc123", "prompt_version": "ficha-doc-1", "instructions": "Regras.", "introducao": "Ficha de documento (JSON).",
        "para_o_modelo": ["contexto", "trechos"], "contexto": {"classe": "AC"}, "trechos": [{"id": 1, "pagina": 1, "texto": "Aprovo."}], "segredo": "fica fora",
        "leitura": {"chave": {"sha256": "f" * 64, "extrator": "html v1", "contexto": "c1", "prompt_version": "ficha-doc-1", "schema_version": "ac.sg.completo",
                              "pedaco_caracteres": 24000, "pedaco": 1, "pedacos": 1}, "familia": "ac", "orgao": "sg", "nivel": "completo", "caracteres_texto": 7},
        "case_number": "08700.000001/2026-01", "source_ref": "protocol:1", "documento": {"sei": "1"}}


class CliMetricsTests(unittest.TestCase):
    def test_everything_the_cli_measures_is_kept_with_the_model_it_says_answered(self) -> None:
        metrics = call_metrics(CLI_OUTPUT, "claude-haiku-5-5")
        self.assertEqual(metrics["modelo_usado"], "claude-haiku-5-5-20261101")
        self.assertEqual(metrics["tokens"], {"entrada": 1200, "saida": 380, "cache_criado": 4345, "cache_lido": 0, "cache_criado_5m": 0, "cache_criado_1h": 4345,
                                             "raciocinio": 60})
        self.assertEqual((metrics["base_custo"], metrics["ttft_ms"], metrics["turnos"], metrics["stop_reason"]), ("list", 900, 2, "tool_use"))
        self.assertNotIn("result", raw_output(CLI_OUTPUT))

    def test_parse_carries_the_metrics_and_the_raw_output(self) -> None:
        result = parse_cli_output(0, json.dumps(CLI_OUTPUT), "", "claude-haiku-5-5")
        self.assertEqual((result.response["categoria"], result.metrics["duracao_ms"], result.raw["session_id"]), ("parecer", 4100, "s-1"))


class ReadingFilesTests(unittest.TestCase):
    def test_the_model_sees_only_what_the_pack_names(self) -> None:
        prompt = prompt_for(PACK)
        self.assertTrue(prompt.startswith("Ficha de documento (JSON)."))
        self.assertNotIn("fica fora", prompt)

    def test_a_reading_is_one_folder_by_document_and_method_and_counts_as_read(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertFalse(already_read(root, PACK, "claude-haiku-5-5", "medium"))
            result = CallResult(CLI_OUTPUT["structured_output"], {}, 0.0012, "", call_metrics(CLI_OUTPUT, "claude-haiku-5-5"), raw_output(CLI_OUTPUT))
            folder = write_reading(root, PACK, result, model="claude-haiku-5-5", effort="medium", code=CodeVersion("c0ffee", False), runner="r 0.1")
            self.assertEqual(folder, reading_folder(root, PACK, "claude-haiku-5-5", "medium"))
            self.assertEqual(folder.relative_to(root).as_posix(), "f" * 64 + "/ficha-doc-1__claude-haiku-5-5__medium__abc123")
            meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
            self.assertEqual((meta["id_leitura"], meta["tokens"]["cache_criado_1h"], meta["git_commit"]), (reading_id(PACK, "claude-haiku-5-5", "medium"), 4345, "c0ffee"))
            self.assertTrue(already_read(root, PACK, "claude-haiku-5-5", "medium"))
            self.assertFalse(already_read(root, PACK, "claude-haiku-5-5", "low"))

    def test_a_reading_pack_without_a_readings_folder_is_refused_before_any_call(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            packs = Path(directory) / "leituras.jsonl"
            packs.write_text(json.dumps({**PACK, "variable": "leitura_documento"}) + "\n", encoding="utf-8")

            def no_call(*_: object) -> CallResult:
                raise AssertionError("chamou o modelo")
            with self.assertRaisesRegex(ValueError, "--leituras"):
                run_packs(packs, Path(directory) / "respostas.jsonl", model="m", caller=no_call)

    def test_an_answer_out_of_shape_is_kept_as_no_answer(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            folder = write_reading(Path(directory), PACK, CallResult({"answer": None, "reason": "resposta fora do formato pedido"}), model="m", effort="low",
                                   code=CodeVersion(), runner="r")
            self.assertIsNone(json.loads((folder / "resposta.json").read_text(encoding="utf-8")))
            self.assertTrue(json.loads((folder / "meta.json").read_text(encoding="utf-8"))["sem_resposta"])
            self.assertFalse(already_read(Path(directory), PACK, "m", "low"))  # asked again on the next run


if __name__ == "__main__":
    unittest.main()
