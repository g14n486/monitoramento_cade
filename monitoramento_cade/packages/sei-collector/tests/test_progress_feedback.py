import io
import unittest

from sei_collector.collection.progress import ProgressReporter
from sei_collector.collection.run_log import CollectionSummary

NUMBER_1 = "08700.001234/2026-12"
NUMBER_2 = "08700.005678/2026-99"


class FakeTty(io.StringIO):
    def isatty(self) -> bool:
        return True


class ProgressFeedbackTests(unittest.TestCase):
    def test_non_tty_stream_emits_plain_counters_without_ansi_codes(self) -> None:
        stream = io.StringIO()
        reporter = ProgressReporter(stream=stream)
        summary = CollectionSummary(run_id="r1", command_name="collect")

        reporter.start_discovery(2)
        reporter.complete_search_window(1, 2, "100000512||", 3, 3)
        reporter.start_cases(2, download_documents=True)
        summary.case_pages_collected = 1
        summary.documents_downloaded = 1
        reporter.complete_case(1, 2, NUMBER_1, summary)
        reporter.report_error("document", f"{NUMBER_2}:102", "HTTPError", "HTTP 500")
        summary.case_pages_collected = 2
        summary.documents_failed = 1
        reporter.complete_case(2, 2, NUMBER_2, summary)
        reporter.finish()

        output = stream.getvalue()
        self.assertNotIn("\r", output)
        self.assertNotIn("\033", output)
        self.assertIn("[Busca 1/2 | faltam 1]", output)
        self.assertIn("[Processos 1/2 (50.0%) | coletados: 1", output)
        self.assertIn("faltam: 1", output)
        self.assertIn("[Processos 2/2 (100.0%) | coletados: 2", output)
        self.assertIn("faltam: 0", output)
        self.assertIn("[ERRO] [document]", output)

    def test_tty_stream_uses_live_carriage_return_and_preserves_errors(self) -> None:
        tty = FakeTty()
        reporter = ProgressReporter(stream=tty)
        summary = CollectionSummary(run_id="r2", command_name="collect")

        reporter.update_search_page(1, 2, 15, 45)
        reporter.update_document(1, 2, 1, 3, f"{NUMBER_1}:101")
        reporter.report_error("document", f"{NUMBER_1}:102", "TimeoutError", "Read timed out")
        summary.case_pages_collected = 1
        reporter.complete_case(1, 2, NUMBER_1, summary)
        reporter.finish()

        output = tty.getvalue()
        self.assertIn("\r\033[K", output)
        self.assertIn("faltam 30", output)
        self.assertIn("Peças 1/3 (faltam 2)", output)
        self.assertIn("\n[ERRO] [document]", output)
        self.assertTrue(output.endswith("\n"))


if __name__ == "__main__":
    unittest.main()
