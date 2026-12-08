import tomllib
from pathlib import Path


def read_settings(file: Path):
    with file.open("rb") as stream:
        config = tomllib.load(stream)
    paths = {name: (file.resolve().parent / config["paths"][name]).resolve()
             for name in ("data", "cache", "logs")}
    for name, path in paths.items():
        if ".old" in path.parts:
            raise ValueError(f"paths.{name} aponta para .old.")
        if any(path.is_relative_to(other) for key, other in paths.items() if key != name):
            raise ValueError(f"paths.{name} deve ter uma raiz própria.")
    source = config["sources"]["sei"]
    for key in ("max_attempts", "connect_timeout_seconds", "read_timeout_seconds", "retry_budget_seconds",
                "max_download_mib", "default_retry_after_seconds"):
        if source[key] <= 0:
            raise ValueError(f"sources.sei.{key} deve ser positivo.")
    if source["min_interval_seconds"] < 0 or config["collection"]["inventory_max_age_hours"] < 0:
        raise ValueError("O intervalo de acesso e a validade do inventário devem ser não negativos.")
    config["paths"] = paths
    return config
