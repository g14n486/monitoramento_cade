import logging
import tempfile
import unittest
from pathlib import Path

from sei_collector.collection.run_log import CollectionSummary, open_run_log


class RunLogTests(unittest.TestCase):
    def test_open_run_log_routes_logging_to_a_followable_file_and_updates_latest(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            logs_dir = Path(directory) / "logs"
            log = logging.getLogger("sei_collector.test")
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
            self.assertIn("sei_collector.test", content)
            self.assertIn("RESUMO DA COLETA", content)
            self.assertIn("Erros registrados (1):", content)
            self.assertNotIn("after the run", content)
            latest = logs_dir / "sei" / "latest.log"
            self.assertTrue(latest.is_symlink())
            self.assertEqual(latest.resolve(), log_path.resolve())
