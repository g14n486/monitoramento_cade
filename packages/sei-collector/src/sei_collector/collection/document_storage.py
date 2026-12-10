"""Durable atomic storage for downloaded SEI protocol documents."""

import hashlib
from dataclasses import dataclass
from pathlib import Path

from run_toolkit.atomic_files import write_file_atomically
from sei_collector.portal.http_models import HttpResponse


@dataclass(frozen=True, slots=True)
class StoredDocumentResult:
    relative_path: str
    sha256: str
    byte_size: int


class SeiDocumentStore:
    """Stores verified public protocol documents under var/data/sei/documents/."""

    def __init__(self, data_root: Path) -> None:
        self._data_root = data_root

    def save_document(
        self,
        normalized_number: str,
        sei_document_id: str,
        response: HttpResponse,
        file_format: str,
    ) -> StoredDocumentResult:
        digest = _response_sha256(response)
        extension = _extension_for_format(file_format)
        relative = Path("sei") / "documents" / normalized_number / f"{sei_document_id}_{digest[:12]}{extension}"
        destination = self._data_root / relative
        if not destination.is_file():
            write_file_atomically(destination, response.body)
        return StoredDocumentResult(
            relative_path=str(relative),
            sha256=digest,
            byte_size=destination.stat().st_size,
        )


def _response_sha256(response: HttpResponse) -> str:
    if isinstance(response.body, bytes):
        return hashlib.sha256(response.body).hexdigest()
    with response.body.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _extension_for_format(file_format: str) -> str:
    known = {"pdf": ".pdf", "html": ".html", "zip": ".zip"}
    return known.get(file_format, ".bin")
