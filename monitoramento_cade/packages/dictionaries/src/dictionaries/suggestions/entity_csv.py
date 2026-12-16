"""Changing one row of a law firm or consultancy CSV and leaving every other byte as the person saved it.

The file keeps its byte order mark, its delimiter and its line ends; a quoted cell spanning lines stays as it was. Only the
row that gains a term is written again, and a new entity is a new row at the end.
"""

import csv
import io

from document_text.text_matching import normalize_for_matching

HEADER = ("nome", "apelidos", "dominios", "pessoas")
_BOM = "﻿"


def add_term(text: str, entity_name: str, column: str, value: str) -> str:
    """Append ``value`` to the ``|`` list in ``column`` of the row named ``entity_name``; an error when there is no such row."""
    bom, body, delimiter, newline = _layout(text)
    lines = body.splitlines(keepends=True)
    header, rows = _rows_with_lines(body, delimiter)
    index = header.index(column)
    for row, first, last in rows:
        if normalize_for_matching(row[0]) == normalize_for_matching(entity_name):
            row = [*row, *[""] * (len(header) - len(row))]
            row[index] = f"{row[index]}|{value}" if row[index].strip() else value
            lines[first:last] = [_serialize(row, delimiter, newline)]
            return bom + "".join(lines)
    raise KeyError(f"Não há a entidade '{entity_name}' no arquivo.")


def add_entity(text: str, name: str) -> str:
    """A new row with only the name; a missing or empty file gets the header first."""
    if not text.strip():
        return _serialize(list(HEADER), ";", "\n") + _serialize([name, "", "", ""], ";", "\n")
    bom, body, delimiter, newline = _layout(text)
    ending = "" if body.endswith(("\n", "\r")) else newline
    return bom + body + ending + _serialize([name, "", "", ""], delimiter, newline)


def _layout(text: str) -> tuple[str, str, str, str]:
    bom = _BOM if text.startswith(_BOM) else ""
    body = text[len(bom):]
    first_line = body.split("\n", 1)[0]
    delimiter = ";" if first_line.count(";") >= first_line.count(",") else ","
    return bom, body, delimiter, "\r\n" if "\r\n" in body else "\n"


def _rows_with_lines(body: str, delimiter: str) -> tuple[list[str], list[tuple[list[str], int, int]]]:
    """The header and every row with the physical lines it spans ([first, last) indexes of ``splitlines``)."""
    reader = csv.reader(io.StringIO(body, newline=""), delimiter=delimiter)
    header = next(reader)
    rows, start = [], reader.line_num
    for row in reader:
        rows.append((row, start, reader.line_num))
        start = reader.line_num
    return header, rows


def _serialize(row: list[str], delimiter: str, newline: str) -> str:
    buffer = io.StringIO()
    csv.writer(buffer, delimiter=delimiter, lineterminator=newline).writerow(row)
    return buffer.getvalue()
