"""Failures a collection run records and survives (anything else aborts the run)."""

import sqlite3
from http.client import HTTPException

from run_toolkit.exceptions import ExpectedError

RECOVERABLE_ERRORS = (ExpectedError, OSError, ValueError, HTTPException, sqlite3.Error)


class SourcePausedError(ExpectedError):
    """A source must pause before another HTTP request may contact it."""


class SourceSuspendedError(SourcePausedError):
    """A source returned an access challenge or HTTP 403 and requires human review."""


class SourceCooldownError(SourcePausedError):
    """A source is in rate-limit cooldown until a future timestamp."""


class TransportError(ExpectedError, OSError):
    """HTTP transport failed after exhausting retries or budget."""


class HtmlParseError(ExpectedError, ValueError):
    """Expected HTML structure was missing or inconsistent."""


class CasePageMismatchError(HtmlParseError):
    """The fetched case page does not match the requested process."""


class InvalidDocumentError(ExpectedError, ValueError):
    """Downloaded document bytes are empty or incompatible with expected formats."""
