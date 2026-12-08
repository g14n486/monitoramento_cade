"""HTTP request and response contracts independent of a particular source."""
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class HttpRequest:
    url: str
    fields: dict | None = None


@dataclass(frozen=True)
class HttpResponse:
    url: str
    body: bytes | Path
    media: str
    etag: str = ""
    modified: str = ""

    def read(self, limit=None):
        if isinstance(self.body, bytes):
            return self.body[:limit]
        with self.body.open("rb") as stream:
            return stream.read() if limit is None else stream.read(limit)

    def close(self):
        if isinstance(self.body, Path):
            self.body.unlink(missing_ok=True)


