"""Errors raised by the case store."""

from run_toolkit.exceptions import ExpectedError


class DatabaseSchemaError(ExpectedError):
    """The database file was created by an incompatible schema version."""


class DatabaseLockError(ExpectedError):
    """Another process holds the exclusive writer lock on the database."""
