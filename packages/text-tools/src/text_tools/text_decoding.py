"""Decoding of portal bytes whose encoding is declared as latin-1 but is not uniform.

The SEI public search serves pages as ``iso-8859-1`` (which browsers read as Windows-1252),
yet titles typed by users sometimes carry UTF-8 sequences inside the same line, for example
``Question\\xe1rio R\\xc3\\x81DIO``. Reading everything as one charset yields ``RÃ\\x81DIO``.
"""

import codecs
import re

# Exact sequence lengths: a looser pattern could swallow a following Windows-1252 byte.
_UTF8_SEQUENCE = re.compile(rb"[\xc2-\xdf][\x80-\xbf]|[\xe0-\xef][\x80-\xbf]{2}|[\xf0-\xf4][\x80-\xbf]{3}")
_KEEP_UNDEFINED_BYTES = "keep-undefined-bytes"
LATIN1_FAMILY = frozenset({"iso-8859-1", "latin-1", "latin1", "us-ascii", "windows-1252", "cp1252"})


def _keep_undefined_bytes(error: UnicodeError) -> tuple[str, int]:
    """Map the few bytes Windows-1252 leaves undefined to their C1 code points instead of U+FFFD."""
    if not isinstance(error, UnicodeDecodeError):
        raise error
    return error.object[error.start : error.end].decode("latin-1"), error.end


codecs.register_error(_KEEP_UNDEFINED_BYTES, _keep_undefined_bytes)


def decode_portal_bytes(body: bytes) -> str:
    """Decode as Windows-1252 except for well-formed UTF-8 sequences, which are decoded as UTF-8.

    Heuristic, deliberately documented: a Windows-1252 text that happens to contain a byte
    pair shaped like a UTF-8 sequence (for example ``Ã`` followed by ``©``) is read as UTF-8.
    In Portuguese legal titles such pairs do not occur as genuine Windows-1252.
    """
    parts: list[str] = []
    position = 0
    for match in _UTF8_SEQUENCE.finditer(body):
        parts.append(_decode_windows_1252(body[position : match.start()]))
        parts.append(_decode_utf8_or_windows_1252(match.group()))
        position = match.end()
    parts.append(_decode_windows_1252(body[position:]))
    return "".join(parts)


def _decode_windows_1252(chunk: bytes) -> str:
    return chunk.decode("windows-1252", errors=_KEEP_UNDEFINED_BYTES)


def _decode_utf8_or_windows_1252(sequence: bytes) -> str:
    """Overlong or out-of-range sequences match the pattern but are not UTF-8; keep them as latin-1 text."""
    try:
        return sequence.decode("utf-8")
    except UnicodeDecodeError:
        return _decode_windows_1252(sequence)
