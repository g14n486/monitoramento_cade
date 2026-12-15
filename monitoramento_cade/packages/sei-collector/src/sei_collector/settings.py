"""Collector settings: the SEI source and the collection window, read from the shared config.toml."""

from dataclasses import dataclass
from pathlib import Path

from run_toolkit.config import AppConfig, LoggingConfig, PathsConfig, load_config, read_config_toml
from run_toolkit.exceptions import ConfigurationError


@dataclass(frozen=True, slots=True)
class CollectionConfig:
    window_days: int
    case_page_refresh_days: int  # a stored case page younger than this is reused instead of asking the portal again
    search_window_settled_days: int = 30  # a window searched this long after its end is not searched again by later runs
    skip_document_types: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class SessionBudget:
    """How much one session may ask of the SEI before resting: the portal answers sustained volume with a challenge."""

    max_requests: int
    max_mib: int
    rest_minutes: float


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
    session_budget: SessionBudget


@dataclass(frozen=True, slots=True)
class CollectorConfig:
    app: AppConfig
    collection: CollectionConfig
    sei: SeiSourceConfig

    @property
    def paths(self) -> PathsConfig:
        return self.app.paths

    @property
    def logging(self) -> LoggingConfig:
        return self.app.logging


def load_collector_config(config_file: Path) -> CollectorConfig:
    """Load the general config plus the [collection] and [sources.sei] sections the collector needs."""
    app = load_config(config_file)
    raw = read_config_toml(config_file)
    return CollectorConfig(
        app=app,
        collection=_parse_collection(raw.get("collection")),
        sei=_parse_sei_source(raw.get("sources", {}).get("sei")),
    )


def _parse_collection(raw_collection: dict | None) -> CollectionConfig:
    if not isinstance(raw_collection, dict):
        raise ConfigurationError("Seção [collection] ausente.")
    if "inventory_max_age_hours" in raw_collection:
        raise ConfigurationError("collection.inventory_max_age_hours foi substituído por collection.case_page_refresh_days (em dias); ver config.toml.")
    window_days = int(raw_collection["window_days"])
    refresh_days = int(raw_collection["case_page_refresh_days"])
    settled_days = int(raw_collection["search_window_settled_days"])
    if settled_days < 0:
        raise ConfigurationError("collection.search_window_settled_days deve ser não negativo.")
    if window_days <= 0:
        raise ConfigurationError("collection.window_days deve ser positivo.")
    if refresh_days < 0:
        raise ConfigurationError("collection.case_page_refresh_days deve ser não negativo.")
    skipped = raw_collection.get("skip_document_types", [])
    if not isinstance(skipped, list) or not all(isinstance(name, str) and name.strip() for name in skipped):
        raise ConfigurationError("collection.skip_document_types deve ser uma lista de tipos de peça.")
    return CollectionConfig(window_days=window_days, case_page_refresh_days=refresh_days, search_window_settled_days=settled_days,
                            skip_document_types=tuple(skipped))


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
        "session_max_requests",
        "session_max_mib",
        "session_rest_minutes",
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
        session_budget=SessionBudget(
            max_requests=int(raw_sei["session_max_requests"]),
            max_mib=int(raw_sei["session_max_mib"]),
            rest_minutes=float(raw_sei["session_rest_minutes"]),
        ),
    )
