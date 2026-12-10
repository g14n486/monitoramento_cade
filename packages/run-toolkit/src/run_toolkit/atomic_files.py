"""Atomic file publication on the destination filesystem."""

import os
import shutil
import tempfile
from pathlib import Path


def write_file_atomically(destination: Path, content: bytes | Path) -> None:
    """Write bytes or copy a source file to destination via atomic rename."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent, suffix=".part", delete=False) as pending:
        pending_path = Path(pending.name)
        try:
            if isinstance(content, bytes):
                pending.write(content)
            else:
                with content.open("rb") as source:
                    shutil.copyfileobj(source, pending)
            pending.flush()
            os.fsync(pending.fileno())
            pending.close()
            os.replace(pending_path, destination)
        finally:
            pending_path.unlink(missing_ok=True)
