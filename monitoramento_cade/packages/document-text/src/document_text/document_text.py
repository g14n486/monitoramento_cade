"""Text of the downloaded documents, read without any model: the PDF text layer (``pdftotext``) or HTML.

A scanned PDF has no text layer; it is reported as ``NO_TEXT_LAYER`` and never treated as "searched and found
nothing". Results are kept in the text store by the file's sha256 and the extractor that read it (program, version and options), so a
rebuild does not read the same file twice, and a new extractor reads every file again instead of mixing texts of two origins.
"""

import hashlib
import html
import json
import re
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Protocol

from document_text.text_decoding import decode_portal_bytes
from document_text.text_store import TextStore

OK, NO_TEXT_LAYER, UNSUPPORTED_FORMAT, UNREADABLE = "ok", "sem_camada_de_texto", "formato_nao_suportado", "ilegivel"  # stored as text_status
# Texts stored before the builder wrote its values in Portuguese (schema 16) keep the English word; the store is durable, so it is read as today's.
_STATUS_STORED_BEFORE_16 = {"no_text_layer": NO_TEXT_LAYER, "unsupported_format": UNSUPPORTED_FORMAT}
# Part of the extractor's identity: texts cached before blank pages were kept have shifted page numbers and are read again.
_PAGE_NUMBERING = "paginas-do-pdf"
MIN_CHARS_FOR_TEXT_LAYER = 20
PDFTOTEXT_TIMEOUT_SECONDS = 120
_TAGS = re.compile(r"<(script|style)\b.*?</\1>|<[^>]+>", re.IGNORECASE | re.DOTALL)
_BLOCK_TAGS = re.compile(r"</?(?:p|div|br|tr|li|h\d|table)\b[^>]*>", re.IGNORECASE)
_PDF_OPTIONS = ("-enc", "UTF-8", "-layout")
# Bump the number whenever _from_html changes what it returns: the cache is keyed by it.
HTML_EXTRACTOR = "html: remoção de etiquetas por expressão regular, v1"


@dataclass(frozen=True, slots=True)
class DocumentText:
    status: str
    pages: tuple[str, ...] = ()
    extractor: str = ""  # which program, version and options produced the pages; empty when nothing could read the format


def extractor_for(file_format: str) -> str:
    """The extractor that reads this format, or "" when none does (zip, rar, an unknown format)."""
    if file_format == "pdf":
        return _pdf_extractor()
    return HTML_EXTRACTOR if file_format == "html" else ""


def read_document_text(file_path: Path, file_format: str, sha256: str, store: TextStore) -> DocumentText:
    """The text of one stored file, from the store when this exact file was read before by the same extractor."""
    extractor = extractor_for(file_format)
    name = f"{sha256}.{short_id(extractor)}.json" if sha256 else None
    stored = store.stored(name) if name is not None else None
    if stored is not None:
        kept = json.loads(stored.read_text(encoding="utf-8"))
        return DocumentText(_STATUS_STORED_BEFORE_16.get(kept["status"], kept["status"]), tuple(kept["pages"]), kept["extractor"])
    result = _extract(file_path, file_format, extractor)
    if name is not None and result.status != UNREADABLE:
        store.write(name, json.dumps({"status": result.status, "pages": list(result.pages), "extractor": result.extractor}, ensure_ascii=False))
    return result


def pages_of(text: str) -> tuple[str, ...]:
    """One string per page of the PDF, split on form feeds. A blank page in the middle stays (empty), so every page after it
    keeps the number it has in the PDF; only the blank tail after the last page with text is dropped."""
    pages = text.split("\f")
    while pages and not pages[-1].strip():
        pages.pop()
    return tuple(pages)


def short_id(extractor: str) -> str:
    return hashlib.sha256(extractor.encode("utf-8")).hexdigest()[:12] if extractor else "sem-extrator"


@cache
def _pdf_extractor() -> str:
    """"pdftotext version 26.11.0 -enc UTF-8 -layout": the version is asked of the installed program once per run."""
    try:
        completed = subprocess.run(["pdftotext", "-v"], capture_output=True, timeout=10, check=False)
        version = (completed.stderr or completed.stdout).decode("utf-8", errors="replace").splitlines()[0].strip()
    except (OSError, subprocess.SubprocessError, IndexError):
        version = "pdftotext (versão desconhecida)"
    return " ".join((version, *_PDF_OPTIONS, _PAGE_NUMBERING))


def _extract(file_path: Path, file_format: str, extractor: str) -> DocumentText:
    if not file_path.is_file():
        return DocumentText(UNREADABLE, (), extractor)
    if file_format == "pdf":
        return _from_pdf(file_path, extractor)
    if file_format == "html":
        return _from_html(file_path)
    return DocumentText(UNSUPPORTED_FORMAT)


def _from_pdf(file_path: Path, extractor: str) -> DocumentText:
    try:
        completed = subprocess.run(["pdftotext", *_PDF_OPTIONS, str(file_path), "-"], capture_output=True,
                                   timeout=PDFTOTEXT_TIMEOUT_SECONDS, check=True)
    except (OSError, subprocess.SubprocessError):
        return DocumentText(UNREADABLE, (), extractor)
    pages = pages_of(completed.stdout.decode("utf-8", errors="replace"))
    has_text = sum(len(p.strip()) for p in pages) >= MIN_CHARS_FOR_TEXT_LAYER
    return DocumentText(OK, pages, extractor) if has_text else DocumentText(NO_TEXT_LAYER, (), extractor)


def _from_html(file_path: Path) -> DocumentText:
    raw = decode_portal_bytes(file_path.read_bytes())
    text = html.unescape(_TAGS.sub("", _BLOCK_TAGS.sub("\n", raw)))
    text = re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n\n", text)).strip()
    return DocumentText(OK, (text,), HTML_EXTRACTOR) if len(text) >= MIN_CHARS_FOR_TEXT_LAYER else DocumentText(NO_TEXT_LAYER, (), HTML_EXTRACTOR)


class DownloadedFile(Protocol):
    """What a reader needs of a downloaded document: where the file is (relative to the files root), its format and hash."""

    @property
    def current_file_path(self) -> str: ...
    @property
    def current_file_format(self) -> str: ...
    @property
    def current_file_sha256(self) -> str: ...


TextReader = Callable[[DownloadedFile], DocumentText]


def text_reader(files_root: Path, store: TextStore) -> TextReader:
    """Reads (and keeps in the store, by file hash) the text of a downloaded file; ``files_root`` is where ``current_file_path`` starts."""
    def read_text(document: DownloadedFile) -> DocumentText:
        return read_document_text(files_root / document.current_file_path, document.current_file_format, document.current_file_sha256, store)
    return read_text
