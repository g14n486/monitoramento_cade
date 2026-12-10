"""Canonical process-number identities and formatting."""

import re

_STANDARD_NUP_RE = re.compile(r"\d{5}\.?\d{6}[/\-]?\d{4}-?\d{2}")


def normalize_process_number(number: str) -> str:
    """Return the 17-digit canonical identifier for a Brazilian NUP process number."""
    if not _STANDARD_NUP_RE.fullmatch(number.strip()):
        raise ValueError(f"Número de processo inválido: {number}")
    return re.sub(r"\D", "", number)


def format_process_number(number: str) -> str:
    """Format a Brazilian process number as NNNNN.NNNNNN/AAAA-DD."""
    digits = normalize_process_number(number)
    return f"{digits[:5]}.{digits[5:11]}/{digits[11:15]}-{digits[15:]}"
