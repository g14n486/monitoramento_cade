"""Every time a document cites another process: where (body or footnote), what kind of process the text says it is, and the words around it.

These are the facts a reader needs before saying whether a citation is a precedent: how often and where a process
is cited, whether the citing document puts it in a footnote (the usual place of case law in a technical note), and
the class of the cited process as the text labels it ("Ato de Concentração nº ...", "Processo Administrativo nº ...").
Nothing here says the citation *is* a precedent; that is a reading, left to a person or to a checked model proposal.
"""

import re
from dataclasses import dataclass

from case_timeline_builder.extraction.case_documents import CaseDocument
from case_timeline_builder.extraction.footnotes import find_footnotes
from case_timeline_builder.extraction.values.extractors import EXTRACTORS

UNKNOWN_CLASS = "desconhecido"
_PROCESS_NUMBER = next(e.pattern for e in EXTRACTORS if e.kind == "processo_citado")
_LABEL_WINDOW = 70
_LISTED = "lista: "  # the class was inherited from an earlier number of the same enumeration; the label follows, once
EXCERPT_CHARS = 700  # a whole sentence or two: 420 cut too many mid-sentence in the first trial
# Longest and most specific first: "APAC" before "AC", "Processo Administrativo para Imposição de Sanções ... Atos de Concentração" before "PA".
_CLASS_LABELS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("APAC", re.compile(r"apac\b|apura[cç][aã]o de ato de concentra[cç][aã]o|imposi[cç][aã]o de san[cç][oõ]es processuais|sanções em atos de concentra", re.I)),
    ("AC", re.compile(r"\bato(?:s)? de concentra[cç][aã]o\b|\bac\b|\bacs\b", re.I)),
    ("PA", re.compile(r"\bprocesso(?:s)? administrativo(?:s)?\b|\bpa\b", re.I)),
    ("IA", re.compile(r"\binqu[eé]rito(?:s)? administrativo(?:s)?\b|\bia\b", re.I)),
    ("PP", re.compile(r"\bprocedimento(?:s)? preparat[oó]rio(?:s)?\b|\bpp\b", re.I)),
    ("TCC", re.compile(r"\brequerimento de tcc\b|\btcc\b|\btermo de compromisso de cessa[cç][aã]o\b", re.I)),
    ("CONSULTA", re.compile(r"\bconsulta\b", re.I)),
)


@dataclass(frozen=True, slots=True)
class CitationMention:
    cited_process: str
    document_ref: str
    page: int
    position: int
    in_footnote: bool
    footnote_number: int | None
    cited_class: str
    class_basis: str  # the label the class was read from, '' when unknown
    excerpt: str  # literal words around the number (the whole note when it sits in a footnote)
    marker_excerpt: str  # for a footnote: the body sentence that calls the note


def find_citation_mentions(own_number: str, documents: tuple[CaseDocument, ...]) -> tuple[CitationMention, ...]:
    mentions = []
    for document in documents:
        for page_number, text in enumerate(document.pages, start=1):
            layout = find_footnotes(text)
            previous: tuple[int, str, str] | None = None  # end, class and basis of the last number on the page
            for match in _PROCESS_NUMBER.finditer(text):
                cited_class, basis = class_from_label(text[max(0, match.start() - _LABEL_WINDOW): match.start()])
                if cited_class == UNKNOWN_CLASS and previous and previous[1] != UNKNOWN_CLASS and _same_list(text[previous[0]: match.start()]):
                    cited_class, basis = previous[1], _LISTED + previous[2].removeprefix(_LISTED)
                previous = (match.end(), cited_class, basis)
                if match[0] == own_number:
                    continue
                note = layout.note_at(match.start())
                mentions.append(CitationMention(
                    match[0], document.source_ref, page_number, match.start(), note is not None, note.number if note else None, cited_class, basis,
                    note.text[:EXCERPT_CHARS] if note else sentence_around(text, match.start(), match.end()),
                    sentence_around(text, note.marker_at, note.marker_at + 1) if note and note.marker_at >= 0 else ""))
    return tuple(mentions)


def _same_list(between: str) -> bool:
    """Two numbers belong to one enumeration ("atos de concentração nº A (X e Y); nº B ...") when short glue, with no sentence end, separates them."""
    return len(between) <= 90 and ". " not in between and "\n" not in between


def class_from_label(preceding: str) -> tuple[str, str]:
    """The class named closest before the number (the label of *this* number, not of an earlier one in the sentence)."""
    best: tuple[int, str, str] | None = None
    for cited_class, pattern in _CLASS_LABELS:
        for found in pattern.finditer(preceding):
            if best is None or found.end() > best[0]:
                best = (found.end(), cited_class, found[0])
    if best is None or len(preceding) - best[0] > 25:  # too far: the label belongs to something else
        return UNKNOWN_CLASS, ""
    return best[1], " ".join(best[2].split())


def sentence_around(text: str, start: int, end: int) -> str:
    """The sentence (or line) holding the span, cut to EXCERPT_CHARS around it; kept literal so a quote from it can be checked."""
    begin = max(text.rfind(". ", 0, start) + 2, text.rfind("\n", 0, start) + 1, start - EXCERPT_CHARS // 2, 0)
    stops = [i for i in (text.find(". ", end), text.find("\n", end)) if i != -1]
    finish = min([*stops, end + EXCERPT_CHARS // 2, len(text)])
    return " ".join(text[begin: finish + 1].split())
