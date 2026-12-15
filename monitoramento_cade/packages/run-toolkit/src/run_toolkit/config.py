"""Immutable general configuration (paths and logging). Source-specific sections belong to the package that uses them."""

import tomllib
from dataclasses import dataclass
from pathlib import Path

from run_toolkit.exceptions import ConfigurationError


DEFAULT_DICT_DIR = "dict"


@dataclass(frozen=True, slots=True)
class PathsConfig:
    data: Path
    cache: Path
    logs: Path
    dict_dir: Path


@dataclass(frozen=True, slots=True)
class LoggingConfig:
    level: str


@dataclass(frozen=True, slots=True)
class AppConfig:
    paths: PathsConfig
    logging: LoggingConfig


def load_config(config_file: Path) -> AppConfig:
    """Load, validate, and return an immutable AppConfig from TOML."""
    raw = read_config_toml(config_file)
    paths = _parse_paths(raw.get("paths"), config_file.resolve().parent)
    return AppConfig(paths=paths, logging=_parse_logging(raw.get("logging", {})))


def read_config_toml(config_file: Path) -> dict:
    """Read the raw TOML so that packages with their own sections (e.g. the collector) can parse them."""
    try:
        with config_file.open("rb") as stream:
            return tomllib.load(stream)
    except OSError as exc:
        raise ConfigurationError(f"Não foi possível ler {config_file}: {exc}") from exc
    except tomllib.TOMLDecodeError as exc:
        raise ConfigurationError(f"TOML inválido em {config_file}: {exc}") from exc


def _parse_paths(raw_paths: dict | None, base_dir: Path) -> PathsConfig:
    if not isinstance(raw_paths, dict):
        raise ConfigurationError("Seção [paths] ausente.")
    raw_paths = {"dict": DEFAULT_DICT_DIR, **raw_paths}
    resolved = {}
    for key in ("data", "cache", "logs", "dict"):
        if key not in raw_paths:
            raise ConfigurationError(f"paths.{key} ausente.")
        path = (base_dir / raw_paths[key]).resolve()
        if ".old" in path.parts:
            raise ConfigurationError(f"paths.{key} aponta para .old.")
        resolved[key] = path
    for key, path in resolved.items():
        if any(path.is_relative_to(other) for other_key, other in resolved.items() if other_key != key):
            raise ConfigurationError(f"paths.{key} deve ter uma raiz própria.")
    return PathsConfig(data=resolved["data"], cache=resolved["cache"], logs=resolved["logs"], dict_dir=resolved["dict"])


def _parse_logging(raw_logging: dict) -> LoggingConfig:
    level = str(raw_logging.get("level", "INFO")).upper()
    return LoggingConfig(level=level)
