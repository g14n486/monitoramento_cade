import tempfile
import unittest
from pathlib import Path

from run_toolkit.exceptions import ConfigurationError
from sei_collector.settings import load_collector_config

SEI_SECTIONS = """
[paths]
data = "var/data"
cache = "var/cache"
logs = "var/logs"

[collection]
window_days = 13
inventory_max_age_hours = 24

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

    def test_collector_config_requires_the_sei_section(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            config_file = Path(directory) / "config.toml"
            config_file.write_text('[paths]\ndata = "d"\ncache = "c"\nlogs = "l"\n', encoding="utf-8")
            with self.assertRaises(ConfigurationError):
                load_collector_config(config_file)
