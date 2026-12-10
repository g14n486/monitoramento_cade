"""Purposeful HTML page cache for SEI inspection without cookie/header bloat."""

import hashlib
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from run_toolkit.atomic_files import write_file_atomically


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
        target = self.case_page_path(normalized_number)
        write_file_atomically(target, html_bytes)
        digest = hashlib.sha256(html_bytes).hexdigest()
        return CachedPageInfo(
            relative_path=str(target.relative_to(self._cache_root)),
            sha256=digest,
            captured_at=time.time(),
        )

    def save_failed_page(self, label: str, html_bytes: bytes) -> str:
        safe_label = "".join(c if c.isalnum() or c in "-_" else "_" for c in label)[:80]
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        target = self._sei_root / "failed_pages" / f"{stamp}_{safe_label}.html"
        write_file_atomically(target, html_bytes)
        return str(target.relative_to(self._cache_root))
