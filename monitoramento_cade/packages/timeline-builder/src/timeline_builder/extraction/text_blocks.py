"""Where in a text a match sits: its line and its paragraph, the units used to tie a value to a name."""

import re

_BLANK_LINE = re.compile(r"\n\s*\n")
CONTEXT_CHARS = 120


def line_around(text: str, start: int, end: int) -> str:
    begin = text.rfind("\n", 0, start) + 1
    finish = text.find("\n", end)
    return text[begin: finish if finish != -1 else len(text)]


def paragraph_around(text: str, start: int, end: int) -> str:
    begin = max((m.end() for m in _BLANK_LINE.finditer(text, 0, start)), default=0)
    following = _BLANK_LINE.search(text, end)
    return text[begin: following.start() if following else len(text)]


def context_around(text: str, start: int, end: int) -> str:
    """A short, single-line excerpt around the match, to show a person where it came from."""
    excerpt = text[max(0, start - CONTEXT_CHARS): end + CONTEXT_CHARS]
    return " ".join(excerpt.split())
