"""What git knows about the dictionary folder: the commits that touched it and its files at each one. Only reads; never commits.

Outside a git checkout there are no commits and no state. Inside one, a file git cannot show is an error: an empty
answer there would be stored as an empty dictionary.
"""

import subprocess
from dataclasses import dataclass
from pathlib import Path

from run_toolkit.exceptions import CadeError
from case_timeline_builder.dictionary_versions.snapshot import DictionarySnapshot

_GIT_TIMEOUT_SECONDS = 30
_FIELD, _RECORD = "\x1f", "\x1e"


class DictionaryGitError(CadeError):
    """Git failed on a commit it said exists."""


@dataclass(frozen=True, slots=True)
class DictionaryCommit:
    commit: str
    author: str
    date: str
    message: str


def dictionary_commits(dict_dir: Path) -> list[DictionaryCommit]:
    """Oldest first; empty outside a git checkout."""
    output = _git_output_or_empty(dict_dir, "log", "--reverse", f"--format=%H{_FIELD}%an{_FIELD}%aI{_FIELD}%s{_RECORD}", "--", ".")
    return [DictionaryCommit(*record.strip("\n").split(_FIELD)) for record in output.split(_RECORD) if record.strip()]


def snapshot_at(dict_dir: Path, commit: str) -> DictionarySnapshot:
    listing = _git_output(dict_dir, "ls-tree", "--name-only", "--full-name", commit, "--", ".").decode("utf-8")
    names = [name for name in listing.splitlines() if name.endswith(".csv")]
    return DictionarySnapshot(tuple(sorted((Path(name).name, _git_output(dict_dir, "show", f"{commit}:{name}")) for name in names)))


def dictionary_git_state(dict_dir: Path) -> tuple[str, bool]:
    """The commit checked out and whether the dictionary folder differs from it ("" and False outside git)."""
    commit = _git_output_or_empty(dict_dir, "rev-parse", "HEAD").strip()
    return (commit, bool(_git_output_or_empty(dict_dir, "status", "--porcelain", "--", ".").strip())) if commit else ("", False)


def _git_output_or_empty(dict_dir: Path, *arguments: str) -> str:
    """For questions whose honest answer outside a git checkout is "nothing"."""
    try:
        return _git_output(dict_dir, *arguments).decode("utf-8")
    except DictionaryGitError:
        return ""


def _git_output(dict_dir: Path, *arguments: str) -> bytes:
    try:
        completed = subprocess.run(["git", "-C", str(dict_dir), *arguments], capture_output=True, timeout=_GIT_TIMEOUT_SECONDS, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        raise DictionaryGitError(f"git {arguments[0]} falhou em {dict_dir}: {exc}") from exc
    if completed.returncode != 0:
        raise DictionaryGitError(f"git {' '.join(arguments[:2])} falhou em {dict_dir}: {completed.stderr.decode('utf-8', 'replace').strip()}")
    return completed.stdout
