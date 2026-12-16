"""Canonical process-number identities and formatting."""

import re

_STANDARD_NUP_RE = re.compile(r"\d{5}\.?\d{6}[/\-]?\d{4}-?\d{2}")


def normalize_process_number(number: str) -> str:
    """Return the 17-digit canonical identifier for a Brazilian NUP process number."""
    if not _STANDARD_NUP_RE.fullmatch(number.strip()):
        raise ValueError(f"Número de processo inválido: {number}")
    return re.sub(r"\D", "", number)


def process_check_digits(number_without_digits: str) -> str:
    """The two check digits of a NUP (NNNNN.NNNNNN/AAAA): modulo 11 over the 15 digits, then over those and the first digit.

    The weights go from 16 (then 17) down to 2, left to right; a result of 10 or 11 is written as its last digit.
    """
    digits = re.sub(r"\D", "", number_without_digits)[:15]
    first = _modulo_11(digits)
    return f"{first}{_modulo_11(digits + str(first))}"


def has_valid_check_digits(number: str) -> bool:
    digits = re.sub(r"\D", "", number)
    return len(digits) == 17 and digits[15:] == process_check_digits(digits[:15])


def _modulo_11(digits: str) -> int:
    total = sum(int(digit) * weight for digit, weight in zip(digits, range(len(digits) + 1, 1, -1), strict=True))
    return (11 - total % 11) % 10


def format_process_number(number: str) -> str:
    """Format a Brazilian process number as NNNNN.NNNNNN/AAAA-DD."""
    digits = normalize_process_number(number)
    return f"{digits[:5]}.{digits[5:11]}/{digits[11:15]}-{digits[15:]}"
