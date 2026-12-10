"""Footnotes of an SEI document: the ``[N]`` markers in the body and the ``[N] text`` lines the document ends with.

The SEI renders a footnote as ``[N]`` where it is called and repeats ``[N]`` at the start of the note, after the
body and before the signature. A run of note lines only counts as the notes section when it is the last such run,
its numbers go up one by one, and every number is also called in the body: otherwise a numbered list would pass
for notes. When the extraction lost the notes (markers without note lines), nothing is invented.
"""

import re
from dataclasses import dataclass

_NOTE_LINE = re.compile(r"(?m)^[ \t\xa0]*\[(\d{1,3})\][ \t\xa0]+(?=\S)")
_MARKER = re.compile(r"\[(\d{1,3})\]")
_SECTION_END = re.compile(r"Documento assinado eletronicamente|A autenticidade deste documento|Referência: Processo n", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class Footnote:
    number: int
    start: int  # offset of the note text (after ``[N]``)
    end: int
    text: str
    marker_at: int  # offset of the first ``[N]`` in the body, -1 when the body never calls it


@dataclass(frozen=True, slots=True)
class FootnoteLayout:
    body_end: int  # offset where the notes section starts (len(text) when there is none)
    notes: tuple[Footnote, ...]
    markers_in_body: int

    def note_at(self, offset: int) -> Footnote | None:
        return next((note for note in self.notes if note.start <= offset < note.end), None)


def find_footnotes(text: str) -> FootnoteLayout:
    lines = list(_NOTE_LINE.finditer(text))
    run = _last_consecutive_run(lines)
    body_end = run[0].start() if run else len(text)
    body_markers = {}
    for marker in _MARKER.finditer(text, 0, body_end):
        body_markers.setdefault(int(marker[1]), marker.start())
    if not run or any(int(line[1]) not in body_markers for line in run):
        return FootnoteLayout(len(text), (), len(body_markers))
    notes = []
    for index, line in enumerate(run):
        following = run[index + 1].start() if index + 1 < len(run) else _section_end(text, line.end())
        note_text = " ".join(text[line.end():following].split())
        notes.append(Footnote(int(line[1]), line.end(), following, note_text, body_markers[int(line[1])]))
    return FootnoteLayout(body_end, tuple(notes), len(body_markers))


def _last_consecutive_run(lines: list[re.Match[str]]) -> list[re.Match[str]]:
    """The longest tail of note lines whose numbers increase by one (the notes section closes the document)."""
    run: list[re.Match[str]] = []
    for line in reversed(lines):
        if run and int(line[1]) != int(run[0][1]) - 1:
            break
        run.insert(0, line)
    return run if run and int(run[0][1]) == 1 else []


def _section_end(text: str, start: int) -> int:
    found = _SECTION_END.search(text, start)
    return found.start() if found else len(text)
