"""Where ``publish`` writes: ``[dashboard] archive`` in config.toml, relative to that file (the dashboard's ``public/data``),
or ``<data>/publicado/archive.db`` when the section is absent."""

from pathlib import Path

from run_toolkit.config import AppConfig, read_config_toml
from run_toolkit.exceptions import ConfigurationError

DEFAULT_ARCHIVE = Path("publicado") / "archive.db"


def archive_path(config_file: Path, config: AppConfig) -> Path:
    section = read_config_toml(config_file).get("dashboard", {})
    if not isinstance(section, dict):
        raise ConfigurationError("[dashboard] deve ser uma seção.")
    written = section.get("archive")
    if written is None:
        return config.paths.data / DEFAULT_ARCHIVE
    if not isinstance(written, str) or not written.endswith(".db"):
        raise ConfigurationError("dashboard.archive deve ser o caminho de um arquivo .db.")
    return (config_file.resolve().parent / written).resolve()
