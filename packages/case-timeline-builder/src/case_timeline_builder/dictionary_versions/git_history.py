"""What git knows about the dictionary folder: the commits that touched it and its files at each one. Only reads; never commits."""

import subprocess
from dataclasses import dataclass
from pathlib import Path

from case_timeline_builder.dictionary_versions.snapshot import DictionarySnapshot

_GIT_TIMEOUT_SECONDS = 30
_FIELD, _RECORD = "\x1f", "\x1e"


@dataclass(frozen=True, slots=True)
class DictionaryCommit:
    commit: str
    author: str
    date: str
    message: str


def dictionary_commits(dict_dir: Path) -> list[DictionaryCommit]:
    """Oldest first; empty outside a git checkout."""
    output = _git_text(dict_dir, "log", "--reverse", f"--format=%H{_FIELD}%an{_FIELD}%aI{_FIELD}%s{_RECORD}", "--", ".")
    return [DictionaryCommit(*record.strip("\n").split(_FIELD)) for record in output.split(_RECORD) if record.strip()]


def snapshot_at(dict_dir: Path, commit: str) -> DictionarySnapshot:
    names = [name for name in _git_text(dict_dir, "ls-tree", "--name-only", "--full-name", commit, "--", ".").splitlines() if name.endswith(".csv")]
    return DictionarySnapshot(tuple(sorted((Path(name).name, _git_bytes(dict_dir, "show", f"{commit}:{name}")) for name in names)))


def dictionary_git_state(dict_dir: Path) -> tuple[str, bool]:
    """The commit checked out and whether the dictionary folder differs from it ("" and False outside git)."""
    commit = _git_text(dict_dir, "rev-parse", "HEAD").strip()
    return (commit, bool(_git_text(dict_dir, "status", "--porcelain", "--", ".").strip())) if commit else ("", False)


def _git_text(dict_dir: Path, *arguments: str) -> str:
    return _git_bytes(dict_dir, *arguments).decode("utf-8")


def _git_bytes(dict_dir: Path, *arguments: str) -> bytes:
    try:
        completed = subprocess.run(["git", "-C", str(dict_dir), *arguments], capture_output=True, timeout=_GIT_TIMEOUT_SECONDS, check=False)
    except (OSError, subprocess.SubprocessError):
        return b""
    return completed.stdout if completed.returncode == 0 else b""
