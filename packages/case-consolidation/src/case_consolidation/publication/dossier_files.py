"""The folder of dossier files beside the published database: one compressed file per case.

A file whose bytes did not change is not written again (its date stays, so a copy to the server sends only what changed);
each file that changes is written beside and renamed over the old one, so a dashboard never reads half a dossier. Files of
cases no longer published are removed after the database that named them has been replaced.
"""

import os
from collections.abc import Iterable
from pathlib import Path


def write_dossiers(folder: Path, dossiers: Iterable[tuple[str, bytes]]) -> tuple[set[str], int]:
    """(the names written or kept, how many were written)."""
    folder.mkdir(parents=True, exist_ok=True)
    names, written = set(), 0
    for name, content in dossiers:
        names.add(name)
        path = folder / name
        if path.exists() and path.read_bytes() == content:
            continue
        temporary = path.with_name(name + ".tmp")
        temporary.write_bytes(content)
        os.replace(temporary, path)
        written += 1
    return names, written


def remove_stale(folder: Path, kept: set[str]) -> int:
    stale = [path for path in folder.iterdir() if path.name not in kept]
    for path in stale:
        path.unlink()
    return len(stale)
