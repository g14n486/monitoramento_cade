"""Conversion of SEI's DD/MM/YYYY [HH:MM] text into ISO-8601 strings."""

import re
from datetime import datetime

_DATE = re.compile(r"\d{2}/\d{2}/\d{4}")
_DATE_TIME = re.compile(r"(\d{2}/\d{2}/\d{4})\s+(\d{2}:\d{2})(?::(\d{2}))?")


def parse_br_date(raw_value: str) -> str:
    """Extract DD/MM/YYYY from raw SEI text and return YYYY-MM-DD, or an empty string."""
    match = _DATE.search(raw_value or "")
    if not match:
        return ""
    return datetime.strptime(match[0], "%d/%m/%Y").date().isoformat()


def parse_br_datetime(raw_value: str) -> str:
    """Extract DD/MM/YYYY HH:MM[:SS] and return local ISO-8601 (YYYY-MM-DDTHH:MM:SS), or an empty string."""
    match = _DATE_TIME.search(raw_value or "")
    if not match:
        return ""
    seconds = match[3] or "00"
    parsed = datetime.strptime(f"{match[1]} {match[2]}:{seconds}", "%d/%m/%Y %H:%M:%S")
    return parsed.isoformat()
