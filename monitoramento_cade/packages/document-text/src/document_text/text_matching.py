"""Accent- and case-insensitive matching that keeps character positions.

Rules are written against ``normalize_for_matching(text)``. Because the normalized text has
exactly the same length as the original, a match span maps back to the original spelling,
which is what events store as evidence.
"""

import unicodedata


class _CharacterMap(dict[int, str]):
    """``str.translate`` table filled on demand: each code point is worked out once, then reused.

    Normalizing character by character in Python dominated the build (13 million calls for 6 cases); a translate table
    runs the loop in C and pays the Unicode lookup only for characters not seen before.
    """

    def __missing__(self, code_point: int) -> str:
        character = chr(code_point)
        decomposed = unicodedata.normalize("NFD", character)
        normalized = (decomposed[0] if decomposed else character).lower()
        self[code_point] = normalized
        return normalized


_CHARACTER_MAP = _CharacterMap()


def normalize_for_matching(text: str) -> str:
    """Lowercase and strip accents character by character (the length never changes)."""
    return text.translate(_CHARACTER_MAP)
