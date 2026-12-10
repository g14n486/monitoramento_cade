import unittest
from datetime import date

from sei_collector.cli import CliCommand, parse_cli_args


class SeiCliTests(unittest.TestCase):
    def test_parse_collect_with_case_number(self) -> None:
        cmd = parse_cli_args(["collect", "08700.002228/2024-34"])
        self.assertIsInstance(cmd, CliCommand)
        self.assertEqual(cmd.command, "collect")
        self.assertEqual(cmd.case_number, "08700.002228/2024-34")
        self.assertIsNone(cmd.start_date)

    def test_parse_discover_with_date_range(self) -> None:
        cmd = parse_cli_args(["discover", "--from", "2026-12-01", "--to", "2026-12-08", "--type", "ordinary_merger"])
        self.assertEqual(cmd.command, "discover")
        self.assertEqual(cmd.start_date, date(2026, 12, 1))
        self.assertEqual(cmd.end_date, date(2026, 12, 8))
        self.assertEqual(cmd.case_type, "ordinary_merger")

    def test_pending_flag_selects_known_cases_and_excludes_searching_options(self) -> None:
        self.assertTrue(parse_cli_args(["collect", "--pending", "--type", "summary_merger"]).pending)
        for conflicting in (["--from", "2026-12-01", "--to", "2026-12-08"], ["08700.002228/2024-34"]):
            with self.assertRaises(SystemExit):
                parse_cli_args(["collect", "--pending", *conflicting])

    def test_all_documents_flag_is_a_collect_option(self) -> None:
        self.assertTrue(parse_cli_args(["collect", "--pending", "--all-documents"]).all_documents)
        self.assertFalse(parse_cli_args(["collect", "08700.002228/2024-34"]).all_documents)
        with self.assertRaises(SystemExit):
            parse_cli_args(["discover", "--all-documents"])

    def test_rejects_mismatched_date_flags_or_case_with_filters(self) -> None:
        with self.assertRaises(SystemExit):
            parse_cli_args(["collect", "--from", "2026-12-01"])
        with self.assertRaises(SystemExit):
            parse_cli_args(["collect", "08700.002228/2024-34", "--type", "AC"])
