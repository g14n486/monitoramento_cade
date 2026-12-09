"""Immutable configuration loading and validation."""

import tomllib
from dataclasses import dataclass
from pathlib import Path

from .exceptions import ConfigurationError


DEFAULT_DICT_DIR = "dict"


@dataclass(frozen=True, slots=True)
class PathsConfig:
    data: Path
    cache: Path
    logs: Path
    dict_dir: Path


@dataclass(frozen=True, slots=True)
class CollectionConfig:
    window_days: int
    inventory_max_age_hours: int


@dataclass(frozen=True, slots=True)
class SeiSourceConfig:
    base_url: str
    search_path: str
    allowed_hosts: tuple[str, ...]
    min_interval_seconds: float
    connect_timeout_seconds: float
    read_timeout_seconds: float
    max_attempts: int
    retry_budget_seconds: float
    default_retry_after_seconds: int
    max_download_mib: int
    search_params: dict[str, str]
    case_types: dict[str, str]
    headers: dict[str, str]


@dataclass(frozen=True, slots=True)
class LoggingConfig:
    level: str


@dataclass(frozen=True, slots=True)
class AppConfig:
    paths: PathsConfig
    collection: CollectionConfig
    sei: SeiSourceConfig
    logging: LoggingConfig


def load_config(config_file: Path) -> AppConfig:
    """Load, validate, and return an immutable AppConfig from TOML."""
    try:
        with config_file.open("rb") as stream:
            raw = tomllib.load(stream)
    except OSError as exc:
        raise ConfigurationError(f"Não foi possível ler {config_file}: {exc}") from exc
    except tomllib.TOMLDecodeError as exc:
        raise ConfigurationError(f"TOML inválido em {config_file}: {exc}") from exc

    base_dir = config_file.resolve().parent
    paths = _parse_paths(raw.get("paths"), base_dir)
    collection = _parse_collection(raw.get("collection"))
    sei = _parse_sei_source(raw.get("sources", {}).get("sei"))
    logging_cfg = _parse_logging(raw.get("logging", {}))
    return AppConfig(paths=paths, collection=collection, sei=sei, logging=logging_cfg)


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


def _parse_collection(raw_collection: dict | None) -> CollectionConfig:
    if not isinstance(raw_collection, dict):
        raise ConfigurationError("Seção [collection] ausente.")
    window_days = int(raw_collection["window_days"])
    max_age = int(raw_collection["inventory_max_age_hours"])
    if window_days <= 0:
        raise ConfigurationError("collection.window_days deve ser positivo.")
    if max_age < 0:
        raise ConfigurationError("collection.inventory_max_age_hours deve ser não negativo.")
    return CollectionConfig(window_days=window_days, inventory_max_age_hours=max_age)


def _parse_sei_source(raw_sei: dict | None) -> SeiSourceConfig:
    if not isinstance(raw_sei, dict):
        raise ConfigurationError("Seção [sources.sei] ausente.")
    for positive_key in (
        "max_attempts",
        "connect_timeout_seconds",
        "read_timeout_seconds",
        "retry_budget_seconds",
        "max_download_mib",
        "default_retry_after_seconds",
    ):
        if raw_sei[positive_key] <= 0:
            raise ConfigurationError(f"sources.sei.{positive_key} deve ser positivo.")
    if raw_sei["min_interval_seconds"] < 0:
        raise ConfigurationError("sources.sei.min_interval_seconds deve ser não negativo.")
    return SeiSourceConfig(
        base_url=str(raw_sei["base_url"]),
        search_path=str(raw_sei["search_path"]),
        allowed_hosts=tuple(str(host) for host in raw_sei["allowed_hosts"]),
        min_interval_seconds=float(raw_sei["min_interval_seconds"]),
        connect_timeout_seconds=float(raw_sei["connect_timeout_seconds"]),
        read_timeout_seconds=float(raw_sei["read_timeout_seconds"]),
        max_attempts=int(raw_sei["max_attempts"]),
        retry_budget_seconds=float(raw_sei["retry_budget_seconds"]),
        default_retry_after_seconds=int(raw_sei["default_retry_after_seconds"]),
        max_download_mib=int(raw_sei["max_download_mib"]),
        search_params={str(k): str(v) for k, v in raw_sei.get("search_params", {}).items()},
        case_types={str(k): str(v) for k, v in raw_sei.get("case_types", {}).items()},
        headers={str(k): str(v) for k, v in raw_sei.get("headers", {}).items()},
    )


def _parse_logging(raw_logging: dict) -> LoggingConfig:
    level = str(raw_logging.get("level", "INFO")).upper()
    return LoggingConfig(level=level)
