"""Runner settings: which model, how much effort and how many calls at once, from the ``[ai_runner]`` section of ``config.toml``.

Which model answers is a choice of each installation (cost, daily limit), so it lives in the configuration. What
defines the method (prompt, answer schema, rules, dictionaries) does not: it lives in the code and in git. The
effective values are stamped on every answer and stored with the proposal, so changing this file never hides what was used.
"""

from dataclasses import dataclass
from pathlib import Path

from case_timeline_ai_runner.model_call import DEFAULT_EFFORT, DEFAULT_MODEL
from run_toolkit.config import read_config_toml
from run_toolkit.exceptions import ConfigurationError

SECTION = "ai_runner"
EFFORTS = ("low", "medium", "high", "xhigh", "max")
DEFAULT_WORKERS = 3


@dataclass(frozen=True, slots=True)
class RunnerSettings:
    model: str = DEFAULT_MODEL
    effort: str = DEFAULT_EFFORT
    workers: int = DEFAULT_WORKERS


DEFAULT_RUNNER_SETTINGS = RunnerSettings()


def load_runner_settings(config_file: Path) -> RunnerSettings:
    """Defaults for a missing section or key; a wrong value or an unknown key stops the run (a typo must not silently pick another model)."""
    raw = read_config_toml(config_file).get(SECTION)
    if raw is None:
        return DEFAULT_RUNNER_SETTINGS
    if not isinstance(raw, dict):
        raise ConfigurationError(f"Seção [{SECTION}] inválida.")
    unknown = sorted(set(raw) - {"model", "effort", "workers"})
    if unknown:
        raise ConfigurationError(f"[{SECTION}] não conhece: {', '.join(unknown)}.")
    settings = RunnerSettings(model=str(raw.get("model", DEFAULT_MODEL)).strip(), effort=str(raw.get("effort", DEFAULT_EFFORT)),
                              workers=raw.get("workers", DEFAULT_WORKERS))
    if not settings.model:
        raise ConfigurationError(f"{SECTION}.model não pode ser vazio.")
    if settings.effort not in EFFORTS:
        raise ConfigurationError(f"{SECTION}.effort deve ser um de: {', '.join(EFFORTS)}.")
    if not isinstance(settings.workers, int) or isinstance(settings.workers, bool) or settings.workers <= 0:
        raise ConfigurationError(f"{SECTION}.workers deve ser um inteiro positivo.")
    return settings
