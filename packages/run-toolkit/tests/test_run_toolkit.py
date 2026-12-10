import logging
import tempfile
import unittest
from pathlib import Path

from run_toolkit.atomic_files import write_file_atomically
from run_toolkit.config import AppConfig, load_config
from run_toolkit.exceptions import ConfigurationError
from run_toolkit.run_logger import CollectionSummary, open_run_log


class RunToolkitTests(unittest.TestCase):
    def test_atomic_file_writer_handles_bytes_and_paths_without_part_leftovers(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "doc.pdf"
            write_file_atomically(target, b"%PDF-1.4")
            copy = root / "nested" / "doc.pdf"
            write_file_atomically(copy, target)
            self.assertEqual(copy.read_bytes(), b"%PDF-1.4")
            self.assertEqual(list(copy.parent.glob("*.part")), [])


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
            self.assertEqual(config.logging.level, "INFO")

    def test_load_config_does_not_require_source_sections(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            config_file = Path(directory) / "config.toml"
            config_file.write_text('[paths]\ndata = "d"\ncache = "c"\nlogs = "l"\n', encoding="utf-8")
            config = load_config(config_file)
            self.assertEqual(config.logging.level, "INFO")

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
            log = logging.getLogger("run_toolkit.test")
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
            self.assertIn("run_toolkit.test", content)
            self.assertIn("RESUMO DA COLETA", content)
            self.assertIn("Erros registrados (1):", content)
            self.assertNotIn("after the run", content)
            latest = logs_dir / "sei" / "latest.log"
            self.assertTrue(latest.is_symlink())
            self.assertEqual(latest.resolve(), log_path.resolve())
