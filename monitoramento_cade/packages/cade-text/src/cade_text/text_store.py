"""Where extracted texts are kept: with the data (``<data>/textos``), as durable as the downloaded files they come from.

A file is named by the sha256 of the document and the extractor that read it, so a stored text is valid for as long as
both stay the same. (Until 16/12/2026 a text missing here was copied from the old cache, ``<cache>/text``. That path left the code:
a text that only the old cache has, of a type no build read since 10/12/2026, is extracted again the first time it is needed, which for
the whole base takes about 16 s.)
"""

from dataclasses import dataclass
from pathlib import Path

TEXT_STORE_DIR = "textos"


@dataclass(frozen=True, slots=True)
class TextStore:
    directory: Path

    def stored(self, name: str) -> Path | None:
        """The stored file of this name, or None."""
        path = self.directory / name
        return path if path.is_file() else None

    def write(self, name: str, content: str) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        (self.directory / name).write_text(content, encoding="utf-8")


def text_store_in(data_dir: Path) -> TextStore:
    """The store of the data directory (``[paths] data``)."""
    return TextStore(data_dir / TEXT_STORE_DIR)
