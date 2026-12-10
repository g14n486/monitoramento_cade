"""Text of the downloaded documents, read without any model: the PDF text layer (``pdftotext``) or HTML.

A scanned PDF has no text layer; it is reported as ``NO_TEXT_LAYER`` and never treated as "searched and found
nothing". Results are cached by the file's sha256 so a rebuild does not read the same file twice.
"""

import html
import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from text_tools.text_decoding import decode_portal_bytes

OK = "ok"
NO_TEXT_LAYER = "no_text_layer"
UNSUPPORTED_FORMAT = "unsupported_format"
UNREADABLE = "unreadable"
MIN_CHARS_FOR_TEXT_LAYER = 20
PDFTOTEXT_TIMEOUT_SECONDS = 120
_TAGS = re.compile(r"<(script|style)\b.*?</\1>|<[^>]+>", re.IGNORECASE | re.DOTALL)
_BLOCK_TAGS = re.compile(r"</?(?:p|div|br|tr|li|h\d|table)\b[^>]*>", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class DocumentText:
    status: str
    pages: tuple[str, ...] = ()


def read_document_text(file_path: Path, file_format: str, sha256: str, cache_directory: Path) -> DocumentText:
    """The text of one stored file, from the cache when this exact file was read before."""
    cache_file = cache_directory / f"{sha256}.json" if sha256 else None
    if cache_file is not None and cache_file.is_file():
        stored = json.loads(cache_file.read_text(encoding="utf-8"))
        return DocumentText(stored["status"], tuple(stored["pages"]))
    result = _extract(file_path, file_format)
    if cache_file is not None and result.status != UNREADABLE:
        cache_directory.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps({"status": result.status, "pages": list(result.pages)}, ensure_ascii=False), encoding="utf-8")
    return result


def _extract(file_path: Path, file_format: str) -> DocumentText:
    if not file_path.is_file():
        return DocumentText(UNREADABLE)
    if file_format == "pdf":
        return _from_pdf(file_path)
    if file_format == "html":
        return _from_html(file_path)
    return DocumentText(UNSUPPORTED_FORMAT)


def _from_pdf(file_path: Path) -> DocumentText:
    try:
        completed = subprocess.run(["pdftotext", "-enc", "UTF-8", "-layout", str(file_path), "-"], capture_output=True,
                                   timeout=PDFTOTEXT_TIMEOUT_SECONDS, check=True)
    except (OSError, subprocess.SubprocessError):
        return DocumentText(UNREADABLE)
    pages = tuple(page for page in completed.stdout.decode("utf-8", errors="replace").split("\f") if page.strip())
    return DocumentText(OK, pages) if sum(len(p.strip()) for p in pages) >= MIN_CHARS_FOR_TEXT_LAYER else DocumentText(NO_TEXT_LAYER)


def _from_html(file_path: Path) -> DocumentText:
    raw = decode_portal_bytes(file_path.read_bytes())
    text = html.unescape(_TAGS.sub("", _BLOCK_TAGS.sub("\n", raw)))
    text = re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n\n", text)).strip()
    return DocumentText(OK, (text,)) if len(text) >= MIN_CHARS_FOR_TEXT_LAYER else DocumentText(NO_TEXT_LAYER)
