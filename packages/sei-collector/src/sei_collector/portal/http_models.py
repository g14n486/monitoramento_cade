"""Source-agnostic HTTP request and response value objects."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class HttpRequest:
    """Immutable HTTP request description."""

    url: str
    fields: dict[str, str] | None = None


@dataclass(frozen=True, slots=True)
class HttpResponse:
    """Immutable HTTP response backed by memory bytes or a temporary file."""

    url: str
    body: bytes | Path
    media: str
    charset: str = ""

    def read(self, limit: int | None = None) -> bytes:
        """Read up to limit bytes from the response body."""
        if isinstance(self.body, bytes):
            return self.body if limit is None else self.body[:limit]
        with self.body.open("rb") as stream:
            return stream.read() if limit is None else stream.read(limit)

    def size(self) -> int:
        """Bytes in the body."""
        return len(self.body) if isinstance(self.body, bytes) else self.body.stat().st_size

    def close(self) -> None:
        """Delete any temporary file backing this response."""
        if isinstance(self.body, Path):
            self.body.unlink(missing_ok=True)
