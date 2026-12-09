"""Typed domain and infrastructure exceptions for CADE monitoring."""


class CadeError(Exception):
    """Base exception for all explicit CADE monitoring failures."""


class ConfigurationError(CadeError, ValueError):
    """Invalid or incomplete TOML configuration."""


class DatabaseSchemaError(CadeError):
    """The database file was created by an incompatible schema version."""


class DatabaseLockError(CadeError):
    """Another process holds the exclusive writer lock on the database."""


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
