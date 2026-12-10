import tempfile
import unittest
from pathlib import Path

from run_toolkit.exceptions import ConfigurationError
from sei_collector.settings import SessionBudget, load_collector_config

SEI_SECTIONS = """
[paths]
data = "var/data"
cache = "var/cache"
logs = "var/logs"

[collection]
window_days = 13
case_page_refresh_days = 30
search_window_settled_days = 30

[sources.sei]
base_url = "https://sei.cade.gov.br"
search_path = "/search"
allowed_hosts = ["sei.cade.gov.br"]
min_interval_seconds = 3
connect_timeout_seconds = 10
read_timeout_seconds = 30
max_attempts = 3
retry_budget_seconds = 120
default_retry_after_seconds = 60
max_download_mib = 100
session_max_requests = 200
session_max_mib = 500
session_rest_minutes = 30

[sources.sei.case_types]
ordinary_merger = "100000512"
"""


class CollectorSettingsTests(unittest.TestCase):
    def test_collector_config_reads_the_sei_and_collection_sections_of_the_shared_toml(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "config.toml").write_text(SEI_SECTIONS, encoding="utf-8")
            config = load_collector_config(root / "config.toml")
            self.assertEqual(config.sei.case_types["ordinary_merger"], "100000512")
            self.assertEqual(config.collection.window_days, 13)
            self.assertEqual(config.paths.data, (root / "var/data").resolve())
            self.assertEqual(config.sei.session_budget, SessionBudget(max_requests=200, max_mib=500, rest_minutes=30))
            self.assertEqual(config.collection.skip_document_types, ())
            self.assertEqual(config.collection.case_page_refresh_days, 30)
            self.assertEqual(config.collection.search_window_settled_days, 30)

    def test_the_old_hourly_setting_is_refused_with_the_name_of_the_new_one(self) -> None:
        """Silently ignoring it would make every collection re-read every case page."""
        with tempfile.TemporaryDirectory() as directory:
            config_file = Path(directory) / "config.toml"
            config_file.write_text(SEI_SECTIONS.replace("case_page_refresh_days = 30", "inventory_max_age_hours = 24"), encoding="utf-8")
            with self.assertRaisesRegex(ConfigurationError, "case_page_refresh_days"):
                load_collector_config(config_file)

    def test_settled_window_days_cannot_be_negative(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            config_file = Path(directory) / "config.toml"
            config_file.write_text(SEI_SECTIONS.replace("search_window_settled_days = 30", "search_window_settled_days = -1"), encoding="utf-8")
            with self.assertRaises(ConfigurationError):
                load_collector_config(config_file)

    def test_refresh_days_cannot_be_negative(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            config_file = Path(directory) / "config.toml"
            config_file.write_text(SEI_SECTIONS.replace("case_page_refresh_days = 30", "case_page_refresh_days = -1"), encoding="utf-8")
            with self.assertRaises(ConfigurationError):
                load_collector_config(config_file)

    def test_session_budget_must_be_positive(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            config_file = Path(directory) / "config.toml"
            config_file.write_text(SEI_SECTIONS.replace("session_max_requests = 200", "session_max_requests = 0"), encoding="utf-8")
            with self.assertRaises(ConfigurationError):
                load_collector_config(config_file)

    def test_collector_config_requires_the_sei_section(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            config_file = Path(directory) / "config.toml"
            config_file.write_text('[paths]\ndata = "d"\ncache = "c"\nlogs = "l"\n', encoding="utf-8")
            with self.assertRaises(ConfigurationError):
                load_collector_config(config_file)
