"""Boxes on a PDF page, in points, measured from the top-left corner of the page (pdfium measures from the bottom)."""

Box = tuple[float, float, float, float]  # left, top, right, bottom


def box_from_top(left: float, bottom: float, right: float, top: float, page_height: float) -> Box:
    return (round(left, 1), round(page_height - top, 1), round(right, 1), round(page_height - bottom, 1))


def merge_into_lines(boxes: list[Box]) -> tuple[Box, ...]:
    """Consecutive character boxes on the same line become one box; a box that starts lower than the last ended starts a new line."""
    lines: list[Box] = []
    for box in boxes:
        if lines and box[1] < lines[-1][3]:
            left, top, right, bottom = lines[-1]
            lines[-1] = (min(left, box[0]), min(top, box[1]), max(right, box[2]), max(bottom, box[3]))
        else:
            lines.append(box)
    return tuple(lines)
