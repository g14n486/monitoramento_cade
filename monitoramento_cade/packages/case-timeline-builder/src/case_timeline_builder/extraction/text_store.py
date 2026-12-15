"""Where extracted texts are kept: with the data (``<data>/textos``), as durable as the downloaded files they come from.

A file is named by the sha256 of the document and the extractor that read it, so a stored text is valid for as long as
both stay the same. Texts extracted before the store existed sit in the old cache (``<cache>/text``): the first time one
is asked for, it is copied into the store, never extracted again.
"""

import shutil
from dataclasses import dataclass
from pathlib import Path

from run_toolkit.config import PathsConfig

TEXT_STORE_DIR = "textos"
LEGACY_CACHE_DIR = "text"


@dataclass(frozen=True, slots=True)
class TextStore:
    directory: Path
    legacy_directory: Path | None = None

    def stored(self, name: str) -> Path | None:
        """The stored file of this name, adopting it from the old cache when only that has it; None if neither does."""
        path = self.directory / name
        if path.is_file():
            return path
        legacy = self.legacy_directory / name if self.legacy_directory is not None else None
        if legacy is None or not legacy.is_file():
            return None
        self.directory.mkdir(parents=True, exist_ok=True)
        shutil.copy2(legacy, path)
        return path

    def write(self, name: str, content: str) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        (self.directory / name).write_text(content, encoding="utf-8")


def text_store_of(paths: PathsConfig) -> TextStore:
    return TextStore(paths.data / TEXT_STORE_DIR, paths.cache / LEGACY_CACHE_DIR)
