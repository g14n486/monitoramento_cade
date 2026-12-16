"""Where ``build`` writes the consolidated base and keeps a copy of each base it replaces: ``[consolidacao]`` in config.toml.

The base is shared: the dashboard's server reads it where it is, so it usually lives outside this project (``../data``). Paths
are relative to the config file; without the section both go beside the processing data, as before.
"""

from dataclasses import dataclass
from pathlib import Path

from run_toolkit.config import AppConfig, read_config_toml
from run_toolkit.exceptions import ConfigurationError

SECTION = "consolidacao"
DEFAULT_BASE = "consolidado.sqlite3"
DEFAULT_SNAPSHOTS = "consolidados_anteriores"  # one copy of every replaced base, to compare methods (about 1 MB each)
DEFAULT_FICHAS = "fichas"  # one ficha.md per process, written by ``case-consolidation fichas``


@dataclass(frozen=True, slots=True)
class ConsolidationPaths:
    base: Path
    snapshots: Path
    fichas: Path


def consolidation_paths(config_file: Path, config: AppConfig) -> ConsolidationPaths:
    section = read_config_toml(config_file).get(SECTION, {})
    if not isinstance(section, dict):
        raise ConfigurationError(f"[{SECTION}] deve ser uma seção.")
    root = config_file.resolve().parent
    base = _path(section, "base", root) or config.paths.data / DEFAULT_BASE
    if base.suffix != ".sqlite3":
        raise ConfigurationError(f"{SECTION}.base deve ser o caminho de um arquivo .sqlite3.")
    snapshots = _path(section, "retratos", root) or config.paths.data / DEFAULT_SNAPSHOTS
    fichas = _path(section, "fichas", root) or config.paths.data / DEFAULT_FICHAS
    return ConsolidationPaths(base=base, snapshots=snapshots, fichas=fichas)


def _path(section: dict, key: str, root: Path) -> Path | None:
    written = section.get(key)
    if written is None:
        return None
    if not isinstance(written, str) or not written:
        raise ConfigurationError(f"{SECTION}.{key} deve ser um caminho.")
    return (root / written).resolve()
