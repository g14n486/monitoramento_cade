"""Errors raised by the case store."""

from run_toolkit.exceptions import CadeError


class DatabaseSchemaError(CadeError):
    """The database file was created by an incompatible schema version."""


class DatabaseLockError(CadeError):
    """Another process holds the exclusive writer lock on the database."""
