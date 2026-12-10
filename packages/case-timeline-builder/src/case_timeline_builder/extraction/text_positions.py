"""The second text layer of a PDF: its text runs with the box of each, page by page (``pypdfium2``).

The text the build reads stays the one from ``pdftotext`` (document_text.py); this layer says where things are on the
page, for tables (which row, which column) and for showing a proof. Runs split words at style changes, so a passage is
located by searching the page (document_proof.py), not by joining runs. Kept in the text store like the texts.
"""

import json
from dataclasses import dataclass
from functools import cache
from importlib.metadata import version
from pathlib import Path

import pypdfium2 as pdfium

from case_timeline_builder.extraction.document_text import short_id
from case_timeline_builder.extraction.pdf_geometry import Box, box_from_top
from case_timeline_builder.extraction.text_store import TextStore


@dataclass(frozen=True, slots=True)
class TextRun:
    box: Box
    text: str


PageRuns = tuple[TextRun, ...]


@cache
def positions_extractor() -> str:
    return f"pypdfium2 {version('pypdfium2')} trechos de texto com caixa, v1"


def read_text_runs(file_path: Path, file_format: str, sha256: str, store: TextStore) -> tuple[PageRuns, ...]:
    """The runs of every page of a PDF, from the store when read before; ``()`` for any other format."""
    if file_format != "pdf" or not file_path.is_file():
        return ()
    name = f"{sha256}.{short_id(positions_extractor())}.posicoes.json"
    stored = store.stored(name)
    if stored is not None:
        return tuple(tuple(TextRun(tuple(run[:4]), run[4]) for run in page) for page in json.loads(stored.read_text(encoding="utf-8"))["pages"])
    pages = _runs_of_pdf(file_path)
    store.write(name, json.dumps({"extractor": positions_extractor(), "pages": [[[*run.box, run.text] for run in page] for page in pages]},
                                 ensure_ascii=False))
    return pages


def _runs_of_pdf(file_path: Path) -> tuple[PageRuns, ...]:
    pdf = pdfium.PdfDocument(file_path)
    try:
        return tuple(_runs_of_page(pdf[index]) for index in range(len(pdf)))
    finally:
        pdf.close()


def _runs_of_page(page: pdfium.PdfPage) -> PageRuns:
    text_page, height = page.get_textpage(), page.get_height()
    runs = []
    for index in range(text_page.count_rects()):
        left, bottom, right, top = text_page.get_rect(index)
        text = text_page.get_text_bounded(left, bottom, right, top).strip()
        if text:
            runs.append(TextRun(box_from_top(left, bottom, right, top, height), text))
    return tuple(runs)
