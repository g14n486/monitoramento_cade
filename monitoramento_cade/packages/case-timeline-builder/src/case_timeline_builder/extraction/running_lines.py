"""Running lines: what repeats at the top or bottom of most pages of a document (letterhead, footer, signature stamp).

A running line says something about the whole document (who wrote it, that it is the public version), not about the page
it sits on. Lines are compared by key: digits become ``#`` (page numbers change) and runs of spaces collapse.
Thresholds are fixed here and were frozen before the test cases were measured (docs/validacao_de_padroes.md, H1).
"""

import re
from collections import Counter
from collections.abc import Sequence

EDGE_LINES = 3  # non-empty lines read at the top and at the bottom of each page
MIN_PAGES = 4  # fewer pages cannot show a repetition apart from chance
MIN_SHARE = 0.6  # share of the pages a line must appear on
MIN_KEY_CHARS = 4  # a key shorter than this is a bare number or a stray mark


def line_key(line: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\d", "#", line)).strip()


def edge_lines(page: str) -> list[str]:
    lines = [line for line in page.splitlines() if line.strip()]
    return lines[:EDGE_LINES] + lines[-EDGE_LINES:]


def running_lines(pages: Sequence[str]) -> frozenset[str]:
    """Keys of the lines at the edges of at least ``MIN_SHARE`` of the pages."""
    if len(pages) < MIN_PAGES:
        return frozenset()
    counts: Counter[str] = Counter()
    for page in pages:
        counts.update({line_key(line) for line in edge_lines(page)})
    return frozenset(key for key, count in counts.items() if count >= MIN_SHARE * len(pages) and len(key) >= MIN_KEY_CHARS)
