import logging
import tempfile
import unittest
from pathlib import Path

from cade_core.atomic_files import write_file_atomically
from cade_core.config import AppConfig, load_config
from cade_core.exceptions import ConfigurationError
from cade_core.html_tree import COMMENT_ID_ATTRIBUTE, HtmlTree, element_text, elements_with_class
from cade_core.http_models import HttpRequest, HttpResponse
from cade_core.identifiers import format_process_number, normalize_process_number, try_parse_process_number
from cade_core.run_logger import CollectionSummary, open_run_log


class CorePrimitivesTests(unittest.TestCase):
    def test_process_number_normalizes_and_formats_round_trip(self) -> None:
        self.assertEqual(normalize_process_number("08700.002228/2024-34"), "08700002228202434")
        self.assertEqual(format_process_number("08700002228202434"), "08700.002228/2024-34")
        self.assertEqual(try_parse_process_number("08000.012345/1998-11"), ("08000012345199811", "08000.012345/1998-11"))
        self.assertEqual(try_parse_process_number("0800.012345/98-11"), ("08000123459811", "0800.012345/98-11"))
        self.assertIsNone(try_parse_process_number("not-a-process-number"))
        with self.assertRaises(ValueError):
            normalize_process_number("invalid-case")

    def test_atomic_file_writer_handles_bytes_and_paths_without_part_leftovers(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "doc.pdf"
            write_file_atomically(target, b"%PDF-1.4")
            copy = root / "nested" / "doc.pdf"
            write_file_atomically(copy, target)
            self.assertEqual(copy.read_bytes(), b"%PDF-1.4")
            self.assertEqual(list(copy.parent.glob("*.part")), [])

    def test_html_tree_preserves_nested_text_and_class_lookup(self) -> None:
        tree = HtmlTree(b"<div class='card'>Pedido <strong>publico</strong></div>").root
        card = next(elements_with_class(tree, "card"))
        self.assertEqual(element_text(card), "Pedido publico")

    def test_html_tree_decodes_with_declared_charset_and_exposes_numeric_comments(self) -> None:
        body = "<!-- 42 -->\n<tr><td>Concentração</td></tr><!-- not a number --><tr><td>x</td></tr>".encode("iso-8859-1")
        tree = HtmlTree(body, "iso-8859-1").root
        rows = list(tree.iter("tr"))
        self.assertEqual(element_text(rows[0]), "Concentração")
        self.assertEqual(rows[0].get(COMMENT_ID_ATTRIBUTE), "42")
        self.assertIsNone(rows[1].get(COMMENT_ID_ATTRIBUTE))

    def test_iso_8859_1_label_is_read_as_windows_1252_like_browsers_do(self) -> None:
        tree = HtmlTree("<p>Pátria – Fundo</p>".encode("windows-1252"), "iso-8859-1").root
        self.assertEqual(element_text(tree), "Pátria – Fundo")

    def test_http_response_reads_and_removes_temp_file_on_close(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            temp_file = Path(directory) / "download.part"
            temp_file.write_bytes(b"document-bytes")
            request = HttpRequest("https://sei.cade.gov.br/doc")
            self.assertIsNone(request.fields)
            response = HttpResponse(request.url, temp_file, "application/pdf")
            self.assertEqual(response.read(8), b"document")
            response.close()
            self.assertFalse(temp_file.exists())

    def test_load_config_returns_immutable_app_config(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_file = root / "config.toml"
            config_file.write_text(
                """
[paths]
data = "var/data"
cache = "var/cache"
logs = "var/logs"

[collection]
window_days = 13
inventory_max_age_hours = 24

[sources.sei]
base_url = "https://sei.cade.gov.br"
search_path = "/sei/modulos/pesquisa/md_pesq_processo_pesquisar.php"
allowed_hosts = ["sei.cade.gov.br"]
min_interval_seconds = 3
connect_timeout_seconds = 10
read_timeout_seconds = 30
max_attempts = 3
retry_budget_seconds = 120
default_retry_after_seconds = 60
max_download_mib = 100

[sources.sei.search_params]
acao_externa = "protocolo_pesquisar"

[sources.sei.case_types]
ordinary_merger = "100000512"

[sources.sei.headers]
User-Agent = "SeiCollector/0.1"

[logging]
level = "INFO"
""",
                encoding="utf-8",
            )
            config = load_config(config_file)
            self.assertIsInstance(config, AppConfig)
            self.assertEqual(config.paths.data, (root / "var/data").resolve())
            self.assertEqual(config.sei.case_types["ordinary_merger"], "100000512")

    def test_load_config_rejects_overlapping_paths(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            config_file = Path(directory) / "config.toml"
            config_file.write_text(
                """
[paths]
data = "var/data"
cache = "var/data/cache"
logs = "var/logs"

[collection]
window_days = 13
inventory_max_age_hours = 24

[sources.sei]
base_url = "https://sei.cade.gov.br"
search_path = "/search"
allowed_hosts = ["sei.cade.gov.br"]
min_interval_seconds = 0
connect_timeout_seconds = 10
read_timeout_seconds = 30
max_attempts = 3
retry_budget_seconds = 120
default_retry_after_seconds = 60
max_download_mib = 100

[sources.sei.search_params]
acao_externa = "protocolo_pesquisar"

[sources.sei.case_types]
ordinary_merger = "100000512"

[sources.sei.headers]
User-Agent = "SeiCollector/0.1"

[logging]
level = "INFO"
""",
                encoding="utf-8",
            )
            with self.assertRaises(ConfigurationError):
                load_config(config_file)

    def test_open_run_log_routes_logging_to_a_followable_file_and_updates_latest(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            logs_dir = Path(directory) / "logs"
            log = logging.getLogger("cade_core.test")
            with open_run_log(logs_dir, "sei", "collect", "abc123456789", "INFO") as log_path:
                log.info("Starting SEI collection")
                log.error("Failed document 999: timeout")
                self.assertIn("Starting SEI collection", log_path.read_text(encoding="utf-8"))  # flushed per record
                summary = CollectionSummary(run_id="abc123456789", command_name="collect")
                summary.windows_succeeded = 2
                summary.windows_failed = 1
                summary.record_error("document", "999", "TimeoutError", "Read timed out")
                for line in summary.format_report_lines(status="completed_with_errors"):
                    log.info(line)
            log.info("after the run")
            content = log_path.read_text(encoding="utf-8")
            self.assertIn("ERROR", content)
            self.assertIn("cade_core.test", content)
            self.assertIn("RESUMO DA COLETA", content)
            self.assertIn("Erros registrados (1):", content)
            self.assertNotIn("after the run", content)
            latest = logs_dir / "sei" / "latest.log"
            self.assertTrue(latest.is_symlink())
            self.assertEqual(latest.resolve(), log_path.resolve())
