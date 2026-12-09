"""Accent- and case-insensitive matching that keeps character positions.

Rules are written against ``normalize_for_matching(text)``. Because the normalized text has
exactly the same length as the original, a match span maps back to the original spelling,
which is what events store as evidence.
"""

import unicodedata


def normalize_for_matching(text: str) -> str:
    """Lowercase and strip accents character by character (the length never changes)."""
    return "".join(_without_accent(character).lower() for character in text)


def _without_accent(character: str) -> str:
    decomposed = unicodedata.normalize("NFD", character)
    return decomposed[0] if decomposed else character
