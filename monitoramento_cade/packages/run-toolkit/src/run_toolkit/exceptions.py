"""Errors every stage shares: the base of the failures the code anticipates, and configuration problems."""


class ExpectedError(Exception):
    """A failure the code anticipated and explains: the command lines print it as ``{"erro": ...}`` instead of a traceback."""


class ConfigurationError(ExpectedError, ValueError):
    """Invalid or incomplete TOML configuration."""
