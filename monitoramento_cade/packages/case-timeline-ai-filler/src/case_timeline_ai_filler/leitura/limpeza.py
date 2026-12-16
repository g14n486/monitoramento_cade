"""Less document text per call (plan, 5.3): what repeats on every page or says nothing about the case is removed before the text is cut.

Removed: the electronic-signature stamp and the authenticity notice of the SEI, verification and CRC codes, URLs, and the running lines
(letterhead and footer) the builder already recognizes. A page of the Diário Oficial carries acts of many processes: only the segments
around the number of this process are kept (5.7.2, item 4). Nothing is rewritten; a removed line is simply not sent.
"""

import re
from collections.abc import Sequence

from case_timeline_ai_filler.cloze.segments import Segment, segment_pages, segments_around
from case_timeline_builder.extraction.running_lines import edge_lines, line_key, running_lines

_BOILERPLATE = re.compile(
    r"documento assinado eletronicamente por.*?$|a autenticidade (?:deste|do) documento pode ser conferida.*?$|c[óo]digo verificador\s*\S+|"
    r"c[óo]digo crc\s*\S+|https?://\S+|refer[êe]ncia: processo n[ºo°]?.*?sei n[ºo°]?\s*\d+",
    re.IGNORECASE | re.MULTILINE)
_BLANKS = re.compile(r"[ \t]+\n")
DOU_KINDS = ("publicacao_dou",)
DOU_RADIUS = 8  # segments kept on each side of a mention of the process number


def clean_pages(pages: Sequence[str]) -> tuple[str, ...]:
    running = running_lines(pages)
    cleaned = []
    for page in pages:
        edges = {line for line in edge_lines(page) if line_key(line) in running}
        kept = "\n".join(line for line in page.splitlines() if line not in edges)
        cleaned.append(_BLANKS.sub("\n", _BOILERPLATE.sub("", kept)))
    return tuple(cleaned)


def reading_segments(pages: Sequence[str], document_kind: str, process_number: str) -> tuple[Segment, ...]:
    """The numbered segments sent to the model: the cleaned text, cut into sentences; for a DOU page, only the block of this process."""
    segments = segment_pages(clean_pages(pages))
    if document_kind not in DOU_KINDS or not process_number:
        return segments
    digits = re.sub(r"\D", "", process_number)
    around = segments_around(segments, lambda segment: digits in re.sub(r"\D", "", segment.text), DOU_RADIUS)
    return around or segments
