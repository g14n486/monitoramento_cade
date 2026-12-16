import tempfile
import unittest
from pathlib import Path

from run_toolkit.exceptions import ConfigurationError
from run_toolkit.reading_settings import DEFAULT_READING_SETTINGS, load_reading_settings


class ReadingSettingsTests(unittest.TestCase):
    def load(self, text: str):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"
            path.write_text(text, encoding="utf-8")
            return load_reading_settings(path)

    def test_without_the_section_the_latest_reading_counts(self) -> None:
        self.assertEqual(self.load("[paths]\n"), DEFAULT_READING_SETTINGS)
        self.assertEqual(DEFAULT_READING_SETTINGS.prompt_version, "")

    def test_the_section_chooses_the_method_and_the_piece(self) -> None:
        settings = self.load('[leitura]\nprompt_version = "ficha-doc-1"\nmodelo = "claude-haiku-5-5"\npedaco_caracteres = 12000\njustificativa = "nenhuma"\n')
        self.assertEqual((settings.prompt_version, settings.model, settings.piece_chars, settings.justification), ("ficha-doc-1", "claude-haiku-5-5", 12000, "nenhuma"))
        self.assertEqual(settings.readings_root(Path("/dados")), Path("/dados/leituras").resolve())

    def test_a_typo_stops_the_run(self) -> None:
        for text in ('[leitura]\nmodel = "x"\n', "[leitura]\npedaco_caracteres = 10\n", '[leitura]\njustificativa = "livre"\n'):
            with self.assertRaises(ConfigurationError):
                self.load(text)


if __name__ == "__main__":
    unittest.main()
