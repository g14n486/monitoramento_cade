"""Canonical process-number identities and formatting."""

import re

_STANDARD_NUP_RE = re.compile(r"\d{5}\.?\d{6}[/\-]?\d{4}-?\d{2}")
_LEGACY_CASE_RE = re.compile(r"\d{4,5}\.?\d{5,7}[/\-]?\d{2,4}-?\d{2}")


def normalize_process_number(number: str) -> str:
    """Return the 17-digit canonical identifier for a Brazilian NUP process number."""
    if not _STANDARD_NUP_RE.fullmatch(number.strip()):
        raise ValueError(f"Número de processo inválido: {number}")
    return re.sub(r"\D", "", number)


def format_process_number(number: str) -> str:
    """Format a Brazilian process number as NNNNN.NNNNNN/AAAA-DD."""
    digits = normalize_process_number(number)
    return f"{digits[:5]}.{digits[5:11]}/{digits[11:15]}-{digits[15:]}"


def try_parse_process_number(raw: str) -> tuple[str, str] | None:
    """Parse standard 17-digit or legacy CADE process numbers without raising."""
    cleaned = " ".join(raw.split())
    if _STANDARD_NUP_RE.fullmatch(cleaned):
        digits = re.sub(r"\D", "", cleaned)
        return digits, f"{digits[:5]}.{digits[5:11]}/{digits[11:15]}-{digits[15:]}"
    if _LEGACY_CASE_RE.fullmatch(cleaned):
        digits = re.sub(r"\D", "", cleaned)
        return digits, cleaned
    return None
