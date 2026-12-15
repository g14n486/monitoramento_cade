"""Errors every stage shares: the base of all project errors and configuration problems."""


class CadeError(Exception):
    """Base exception for all explicit CADE monitoring failures."""


class ConfigurationError(CadeError, ValueError):
    """Invalid or incomplete TOML configuration."""
