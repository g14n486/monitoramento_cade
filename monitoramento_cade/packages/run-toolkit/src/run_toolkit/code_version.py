"""Which code produced a result: the git commit and whether the source differed from it.

Shared by every stage that stores a result (the builder's builds, the runner's answers): ``logic_hash`` says which rules and
dictionaries decided the rows, the commit says which code ran them. Both are needed to validate, later, how an old value was
obtained. Outside a git checkout the version is empty, never an error.
"""

import subprocess
from dataclasses import dataclass
from pathlib import Path

_GIT_TIMEOUT_SECONDS = 10
_CODE_PATHSPECS = (":/packages", ":/dict")  # the code and the dictionaries; scratch files elsewhere do not count as a change


@dataclass(frozen=True, slots=True)
class CodeVersion:
    git_commit: str = ""
    modified: bool = False  # tracked or new files under the code differ from the commit


UNKNOWN_CODE_VERSION = CodeVersion()


def current_code_version(directory: Path | None = None) -> CodeVersion:
    """Version of the checkout that contains ``directory`` (this package by default)."""
    directory = directory or Path(__file__).resolve().parent
    commit = _git(directory, "rev-parse", "HEAD")
    if not commit:
        return UNKNOWN_CODE_VERSION
    changes = _git(directory, "status", "--porcelain", "--", *_CODE_PATHSPECS)
    return CodeVersion(commit, modified=bool(changes))


def _git(directory: Path, *arguments: str) -> str:
    try:
        completed = subprocess.run(["git", "-C", str(directory), *arguments], capture_output=True, text=True, timeout=_GIT_TIMEOUT_SECONDS, check=False)
    except (OSError, subprocess.SubprocessError):
        return ""
    return completed.stdout.strip() if completed.returncode == 0 else ""
