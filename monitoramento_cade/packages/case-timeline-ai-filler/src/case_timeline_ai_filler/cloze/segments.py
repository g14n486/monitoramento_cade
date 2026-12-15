"""The text of a document cut into short segments a model can point at by number instead of copying a quote.

Prose is cut into sentences; a table (a line whose columns are separated by runs of spaces, as ``pdftotext`` lays them
out) is cut into lines, so a CNPJ and its CNAE stay in one segment. A long sentence is cut again at a fixed width.
"""

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass

MAX_SEGMENT_CHARS = 600
_PARAGRAPH_BREAK = re.compile(r"\n\s*\n")
_TABLE_COLUMN_GAP = re.compile(r"\S {3,}\S")
_SENTENCE_END = re.compile(r"(?<=[.;:!?])\s+(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ0-9“\"(])")


@dataclass(frozen=True, slots=True)
class Segment:
    page: int
    text: str


def segment_pages(pages: Sequence[str]) -> tuple[Segment, ...]:
    """Every segment of every page, in reading order (pages are numbered from 1)."""
    return tuple(Segment(number, text) for number, page in enumerate(pages, start=1) for text in _segments_of(page))


def segments_around(segments: Sequence[Segment], wanted: Callable[[Segment], bool], radius: int) -> tuple[Segment, ...]:
    """The wanted segments and up to ``radius`` neighbours on each side, in order and without repeats."""
    chosen = {index for index, segment in enumerate(segments) if wanted(segment)}
    widened = {near for index in chosen for near in range(index - radius, index + radius + 1) if 0 <= near < len(segments)}
    return tuple(segments[index] for index in sorted(widened))


def _segments_of(page: str) -> list[str]:
    pieces: list[str] = []
    for paragraph in _PARAGRAPH_BREAK.split(page):
        lines = [line.strip() for line in paragraph.splitlines() if line.strip()]
        if any(_TABLE_COLUMN_GAP.search(line) for line in lines):
            pieces.extend(lines)
        elif lines:
            pieces.extend(sentence for sentence in _SENTENCE_END.split(" ".join(lines)) if sentence.strip())
    return [chunk for piece in pieces for chunk in _cut(piece.strip())]


def _cut(text: str) -> list[str]:
    return [text[start:start + MAX_SEGMENT_CHARS] for start in range(0, len(text), MAX_SEGMENT_CHARS)]
