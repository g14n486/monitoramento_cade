"""Failures a collection run records and survives (anything else aborts the run)."""

import sqlite3
from http.client import HTTPException

from run_toolkit.exceptions import CadeError

RECOVERABLE_ERRORS = (CadeError, OSError, ValueError, HTTPException, sqlite3.Error)


class SourcePausedError(CadeError):
    """A source must pause before another HTTP request may contact it."""


class SourceSuspendedError(SourcePausedError):
    """A source returned an access challenge or HTTP 403 and requires human review."""


class SourceCooldownError(SourcePausedError):
    """A source is in rate-limit cooldown until a future timestamp."""


class TransportError(CadeError, OSError):
    """HTTP transport failed after exhausting retries or budget."""


class HtmlParseError(CadeError, ValueError):
    """Expected HTML structure was missing or inconsistent."""


class CasePageMismatchError(HtmlParseError):
    """The fetched case page does not match the requested process."""


class InvalidDocumentError(CadeError, ValueError):
    """Downloaded document bytes are empty or incompatible with expected formats."""
