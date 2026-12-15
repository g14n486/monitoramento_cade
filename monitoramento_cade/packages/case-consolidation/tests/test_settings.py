import tempfile
import unittest
from pathlib import Path

from run_toolkit.config import load_config
from run_toolkit.exceptions import ConfigurationError

from case_consolidation.settings import consolidation_paths

PATHS = '[paths]\ndata = "data"\ncache = "cache"\nlogs = "logs"\n'


def config_file(text: str) -> Path:
    path = Path(tempfile.mkdtemp()) / "projeto" / "config.toml"
    path.parent.mkdir()
    path.write_text(text, encoding="utf-8")
    return path


def paths_for(text: str):
    path = config_file(text)
    return path, consolidation_paths(path, load_config(path))


class ConsolidationPathsTests(unittest.TestCase):
    def test_the_base_and_its_snapshots_go_where_the_config_says_relative_to_the_config_file(self) -> None:
        path, paths = paths_for(PATHS + '[consolidacao]\nbase = "../data/consolidado.sqlite3"\nretratos = "../data/retratos"\n')
        shared = path.parent.parent / "data"
        self.assertEqual((paths.base, paths.snapshots), ((shared / "consolidado.sqlite3").resolve(), (shared / "retratos").resolve()))

    def test_without_the_section_they_go_beside_the_processing_data(self) -> None:
        path, paths = paths_for(PATHS)
        data = path.parent / "data"
        self.assertEqual((paths.base, paths.snapshots), ((data / "consolidado.sqlite3").resolve(), (data / "consolidados_anteriores").resolve()))

    def test_a_base_that_is_not_a_sqlite3_file_is_refused(self) -> None:
        with self.assertRaises(ConfigurationError):
            paths_for(PATHS + '[consolidacao]\nbase = "../data"\n')

    def test_a_section_that_is_not_a_table_is_refused(self) -> None:
        with self.assertRaises(ConfigurationError):
            paths_for('consolidacao = "x"\n' + PATHS)


if __name__ == "__main__":
    unittest.main()
