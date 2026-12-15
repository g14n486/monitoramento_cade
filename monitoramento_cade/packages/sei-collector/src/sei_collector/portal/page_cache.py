"""Purposeful HTML page cache for SEI inspection without cookie/header bloat."""

import hashlib
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from run_toolkit.atomic_files import write_file_atomically


_HISTORY_LOG = "capturas.tsv"
_HISTORY_HEADER = "capturado_em\tsha256"


@dataclass(frozen=True, slots=True)
class CachedPageInfo:
    relative_path: str
    sha256: str
    captured_at: float


class SeiPageCache:
    """Stores useful SEI HTML pages (search form, case pages, failed pages) without bloat."""

    def __init__(self, cache_root: Path) -> None:
        self._sei_root = cache_root / "sei"
        self._cache_root = cache_root

    def save_search_form(self, html_bytes: bytes) -> str:
        target = self._sei_root / "search_form.html"
        write_file_atomically(target, html_bytes)
        return str(target.relative_to(self._cache_root))

    def case_page_path(self, normalized_number: str) -> Path:
        return self._sei_root / "cases" / normalized_number / "case_page.html"

    def load_fresh_case_page(self, normalized_number: str, max_age_seconds: float) -> bytes | None:
        if max_age_seconds <= 0:
            return None
        path = self.case_page_path(normalized_number)
        if not path.is_file():
            return None
        age = time.time() - path.stat().st_mtime
        if age > max_age_seconds:
            return None
        return path.read_bytes()

    def save_case_page(self, normalized_number: str, html_bytes: bytes) -> CachedPageInfo:
        """Writes the current page and keeps every distinct version by hash, so a change in the case's registration
        (type, rite, parties) survives the next collection. `case_page.html` stays the current one: reparse reads it."""
        target = self.case_page_path(normalized_number)
        write_file_atomically(target, html_bytes)
        digest = hashlib.sha256(html_bytes).hexdigest()
        captured_at = time.time()
        self._keep_in_history(normalized_number, html_bytes, digest, captured_at)
        return CachedPageInfo(
            relative_path=str(target.relative_to(self._cache_root)),
            sha256=digest,
            captured_at=captured_at,
        )

    def case_page_history(self, normalized_number: str) -> list[tuple[str, str]]:
        """(capture time ISO-8601 UTC, sha256) of each version seen, oldest first; a version repeats only after a change."""
        log = self._history_dir(normalized_number) / _HISTORY_LOG
        if not log.is_file():
            return []
        lines = log.read_text(encoding="utf-8").splitlines()[1:]
        return [tuple(line.split("\t", 1)) for line in lines if line]  # type: ignore[misc]

    def _history_dir(self, normalized_number: str) -> Path:
        return self.case_page_path(normalized_number).parent / "historico"

    def _keep_in_history(self, normalized_number: str, html_bytes: bytes, digest: str, captured_at: float) -> None:
        history = self._history_dir(normalized_number)
        snapshot = history / f"{digest}.html"
        if not snapshot.is_file():
            write_file_atomically(snapshot, html_bytes)
        seen = self.case_page_history(normalized_number)
        if seen and seen[-1][1] == digest:
            return
        stamp = datetime.fromtimestamp(captured_at, timezone.utc).isoformat(timespec="seconds")
        lines = [_HISTORY_HEADER, *(f"{when}\t{sha}" for when, sha in seen), f"{stamp}\t{digest}"]
        write_file_atomically(history / _HISTORY_LOG, ("\n".join(lines) + "\n").encode("utf-8"))

    def save_failed_page(self, label: str, html_bytes: bytes) -> str:
        safe_label = "".join(c if c.isalnum() or c in "-_" else "_" for c in label)[:80]
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        target = self._sei_root / "failed_pages" / f"{stamp}_{safe_label}.html"
        write_file_atomically(target, html_bytes)
        return str(target.relative_to(self._cache_root))
