"""The ``[leitura]`` section of config.toml: how documents are read by the model and which reading counts in the consolidated base.

Shared by three stages, so it sits here and not in one of them: case-ai-packs cuts documents into pieces of ``pedaco_caracteres`` and
asks for a short reason or none (``justificativa``); the runner keeps each reading under ``<data>/<diretorio>``; the consolidation
marks as current (``vigente``) the readings of ``prompt_version``, ``modelo`` and ``esforco``. An empty selector means "the
latest reading of each document", so going back to the method of a past date is changing one line here, never rereading.
"""

from dataclasses import dataclass
from pathlib import Path

from run_toolkit.config import read_config_toml
from run_toolkit.exceptions import ConfigurationError

SECTION = "leitura"
JUSTIFICATIONS = ("motivo", "nenhuma")  # the third arm of the pilot (reasoning inside the model) is the effort, not a field
DEFAULT_PIECE_CHARS = 24_000  # about 6 thousand tokens of document text per call; a parameter of the pilot (plan, 3.1)
DEFAULT_DIRECTORY = "leituras"
_KEYS = {"prompt_version", "modelo", "esforco", "pedaco_caracteres", "justificativa", "diretorio"}


@dataclass(frozen=True, slots=True)
class ReadingSettings:
    prompt_version: str = ""
    model: str = ""
    effort: str = ""
    piece_chars: int = DEFAULT_PIECE_CHARS
    justification: str = "motivo"
    directory: str = DEFAULT_DIRECTORY

    def readings_root(self, data_dir: Path) -> Path:
        """Where the runner writes one folder per document read (``<sha256>/<versão>/``); relative paths start at the data folder."""
        return (data_dir / self.directory).resolve()


DEFAULT_READING_SETTINGS = ReadingSettings()


def load_reading_settings(config_file: Path) -> ReadingSettings:
    """Defaults for a missing section or key; an unknown key or a wrong value stops the run, like ``[ai_runner]``."""
    raw = read_config_toml(config_file).get(SECTION) if config_file.exists() else None
    if raw is None:
        return DEFAULT_READING_SETTINGS
    if not isinstance(raw, dict):
        raise ConfigurationError(f"Seção [{SECTION}] inválida.")
    unknown = sorted(set(raw) - _KEYS)
    if unknown:
        raise ConfigurationError(f"[{SECTION}] não conhece: {', '.join(unknown)}.")
    texts = {key: raw.get(key, "") for key in ("prompt_version", "modelo", "esforco")}
    if any(not isinstance(value, str) for value in texts.values()):
        raise ConfigurationError(f"{SECTION}.prompt_version, modelo e esforco são textos (vazio: a leitura mais recente).")
    piece = raw.get("pedaco_caracteres", DEFAULT_PIECE_CHARS)
    if not isinstance(piece, int) or isinstance(piece, bool) or piece < 2_000:
        raise ConfigurationError(f"{SECTION}.pedaco_caracteres deve ser um inteiro de pelo menos 2000.")
    justification = raw.get("justificativa", "motivo")
    if justification not in JUSTIFICATIONS:
        raise ConfigurationError(f"{SECTION}.justificativa deve ser um de: {', '.join(JUSTIFICATIONS)}.")
    directory = raw.get("diretorio", DEFAULT_DIRECTORY)
    if not isinstance(directory, str) or not directory.strip():
        raise ConfigurationError(f"{SECTION}.diretorio deve ser um caminho.")
    return ReadingSettings(texts["prompt_version"].strip(), texts["modelo"].strip(), texts["esforco"].strip(), piece, justification, directory.strip())
