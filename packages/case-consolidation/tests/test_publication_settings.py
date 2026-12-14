import tempfile
import unittest
from pathlib import Path

from run_toolkit.config import load_config
from run_toolkit.exceptions import ConfigurationError

from case_consolidation.publication.settings import archive_path

PATHS = '[paths]\ndata = "data"\ncache = "cache"\nlogs = "logs"\n'


def config_file(text: str) -> Path:
    path = Path(tempfile.mkdtemp()) / "config.toml"
    path.write_text(text, encoding="utf-8")
    return path


class ArchivePathTests(unittest.TestCase):
    def test_the_archive_is_written_where_the_config_says_relative_to_the_config_file(self) -> None:
        path = config_file(PATHS + '[dashboard]\narchive = "../painel/public/data/archive.db"\n')
        self.assertEqual(archive_path(path, load_config(path)), (path.parent.parent / "painel" / "public" / "data" / "archive.db").resolve())

    def test_without_the_section_it_goes_beside_the_data(self) -> None:
        path = config_file(PATHS)
        self.assertEqual(archive_path(path, load_config(path)), (path.parent / "data" / "publicado" / "archive.db").resolve())

    def test_a_path_that_is_not_a_database_file_is_refused(self) -> None:
        path = config_file(PATHS + '[dashboard]\narchive = "../painel/public/data"\n')
        with self.assertRaises(ConfigurationError):
            archive_path(path, load_config(path))


if __name__ == "__main__":
    unittest.main()
