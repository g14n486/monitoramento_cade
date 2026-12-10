"""A proof: the passage a value was read from, resolved to its box on the page of the stored file.

A proof is kept as (file, page, passage) and resolved when asked, by the search of ``pypdfium2`` on that page: the two
extractors break lines and spaces differently, so runs of spaces are collapsed before searching. Nothing is stored.
"""

import re
from dataclasses import dataclass
from pathlib import Path

import pypdfium2 as pdfium

from case_timeline_builder.extraction.document_text import MIN_CHARS_FOR_TEXT_LAYER
from case_timeline_builder.extraction.pdf_geometry import Box, box_from_top, merge_into_lines

FOUND = "encontrado"
NOT_FOUND = "nao_encontrado"  # usually a passage split across lines or table cells
NO_TEXT_LAYER = "sem_camada_de_texto"
PAGE_OUT_OF_RANGE = "pagina_inexistente"
NOT_A_PDF = "sem_pagina"  # an HTML document: the passage is found in its text, there is no page to point at


@dataclass(frozen=True, slots=True)
class PassageProof:
    status: str
    page: int
    boxes: tuple[Box, ...] = ()
    page_size: tuple[float, float] = (0.0, 0.0)


def locate_passage(file_path: Path, file_format: str, page: int, passage: str, occurrence: int = 1) -> PassageProof:
    """The boxes of the ``occurrence``-th match of ``passage`` on ``page`` (counted from 1), case ignored."""
    if file_format != "pdf":
        return PassageProof(NOT_A_PDF, page)
    pdf = pdfium.PdfDocument(file_path)
    try:
        if not 1 <= page <= len(pdf):
            return PassageProof(PAGE_OUT_OF_RANGE, page)
        return _locate_on_page(pdf[page - 1], page, passage, occurrence)
    finally:
        pdf.close()


def _locate_on_page(pdf_page: pdfium.PdfPage, page: int, passage: str, occurrence: int) -> PassageProof:
    text_page, height = pdf_page.get_textpage(), pdf_page.get_height()
    size = (pdf_page.get_width(), height)
    if text_page.count_chars() < MIN_CHARS_FOR_TEXT_LAYER:
        return PassageProof(NO_TEXT_LAYER, page, (), size)
    search = text_page.search(re.sub(r"\s+", " ", passage).strip(), match_case=False)
    match = None
    for _ in range(occurrence):
        match = search.get_next()
        if match is None:
            return PassageProof(NOT_FOUND, page, (), size)
    first, count = match
    boxes = [box_from_top(*text_page.get_charbox(index), height) for index in range(first, first + count)]
    return PassageProof(FOUND, page, merge_into_lines([box for box in boxes if box[2] > box[0]]), size)
