"""The one way the packages stamp a time: UTC, ISO 8601."""

from datetime import UTC, datetime


def utc_now_iso(timespec: str = "seconds") -> str:
    """``timespec`` as in ``datetime.isoformat``: "seconds" for records people read, "auto" or finer where order within a second matters."""
    return datetime.now(UTC).isoformat(timespec=timespec)
