"""Who produced an answer: the exact model and how it was run (and with which code), or a person.

A machine answer (from ``case-timeline-ai-runner``) carries its exact model id, effort and runner version, and they
are stored in columns of their own. An answer typed by a person has only a label. Comparing models or re-validating an
old method depends on telling the two apart, so a free-text label is never promoted to a model id.

Before the runner stamped its own version (answers up to 10/12/2026), it already wrote the model id the CLI reported and the
usage it measured: those answers keep the model id, an empty effort and commit (not recorded, not guessed) and a runner label
saying so. The measured usage is what tells them from a line typed by a person.
"""

from dataclasses import dataclass


RUNNER_BEFORE_STAMP = "case-timeline-ai-runner (anterior ao registro da versão)"


@dataclass(frozen=True, slots=True)
class Producer:
    label: str
    model_id: str = ""
    effort: str = ""
    runner_version: str = ""
    git_commit: str = ""
    code_modified: bool = False


def producer_of(response: dict[str, object], fallback_label: str) -> Producer:
    """The runner stamps ``model``, ``effort`` and ``runner`` on each answer; anything else is labelled by whoever imports it."""
    model_id = str(response.get("model") or "")
    if not response.get("runner"):
        return Producer(model_id, model_id, runner_version=RUNNER_BEFORE_STAMP) if model_id and response.get("usage") else Producer(fallback_label)
    return Producer(model_id or fallback_label, model_id, str(response.get("effort") or ""), str(response["runner"]),
                    str(response.get("git_commit") or ""), bool(response.get("code_modified")))
