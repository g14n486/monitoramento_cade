"""The dictionary folder as bytes: every CSV in it, exactly as saved, so a version can be written back identical and checked by hash."""

import hashlib
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from run_toolkit.atomic_files import write_file_atomically
from case_timeline_builder.domain.dictionaries import Dictionaries, load_dictionaries


@dataclass(frozen=True, slots=True)
class DictionarySnapshot:
    files: tuple[tuple[str, bytes], ...]  # (file name, content), sorted by name

    @property
    def content_sha256(self) -> str:
        digest = hashlib.sha256()
        for name, content in self.files:
            digest.update(name.encode("utf-8") + b"\0" + hashlib.sha256(content).digest())
        return digest.hexdigest()

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(name for name, _ in self.files)


EMPTY_SNAPSHOT = DictionarySnapshot(())


def take_snapshot(dict_dir: Path) -> DictionarySnapshot:
    return DictionarySnapshot(tuple((path.name, path.read_bytes()) for path in sorted(dict_dir.glob("*.csv"))))


def write_snapshot(snapshot: DictionarySnapshot, dict_dir: Path) -> None:
    for name, content in snapshot.files:
        write_file_atomically(dict_dir / name, content)


def dictionaries_of(snapshot: DictionarySnapshot) -> Dictionaries:
    """The dictionaries a snapshot holds, read by the same loader a build uses (so the fingerprint is the build's)."""
    with materialized(snapshot) as directory:
        return load_dictionaries(directory)


@contextmanager
def materialized(snapshot: DictionarySnapshot) -> Iterator[Path]:
    """The snapshot written to a temporary folder, removed afterwards: any reader of ``dict/`` can then read a stored version."""
    with tempfile.TemporaryDirectory(prefix="dicionario-") as directory:
        write_snapshot(snapshot, Path(directory))
        yield Path(directory)
