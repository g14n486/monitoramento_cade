"""A tiny PDF written in the test itself: a page of a real case used as a fixture could leak a test case into development."""

import ctypes
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as raw

PAGE_WIDTH, PAGE_HEIGHT = 595, 842
LEFT_MARGIN = 72
FONT_SIZE = 12.0


def write_pdf(path: Path, pages: list[list[tuple[int, str]]]) -> Path:
    """Each page is a list of (distance from the top in points, text) lines, written in Helvetica from the left margin."""
    pdf = pdfium.PdfDocument.new()
    for lines in pages:
        page = pdf.new_page(PAGE_WIDTH, PAGE_HEIGHT)
        for top, text in lines:
            text_object = raw.FPDFPageObj_NewTextObj(pdf.raw, b"Helvetica", FONT_SIZE)
            wide = ctypes.create_string_buffer((text + "\0").encode("utf-16-le"))
            raw.FPDFText_SetText(text_object, ctypes.cast(wide, ctypes.POINTER(raw.FPDF_WCHAR)))
            raw.FPDFPageObj_Transform(text_object, 1, 0, 0, 1, LEFT_MARGIN, PAGE_HEIGHT - top)
            raw.FPDFPage_InsertObject(page.raw, text_object)
        raw.FPDFPage_GenerateContent(page.raw)
    pdf.save(str(path))
    return path
