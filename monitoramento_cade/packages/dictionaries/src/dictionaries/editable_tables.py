"""Reading the CSV tables people edit by hand (dictionaries, text rules, class profiles), with mistakes named by file and line.

Columns are separated by ``;`` (what Excel in Portuguese saves) or ``,``; several values in one cell are separated
by ``|``. A cell may be quoted and span lines (a real sample copied from a document). A mistake stops the run: a
silently ignored line would hide a fact.
"""

import csv
import io
from collections.abc import Iterator
from pathlib import Path

from run_toolkit.exceptions import ExpectedError


class EditableTableError(ExpectedError):
    """A hand-edited table has a mistake the person editing it can fix."""


def read_rows(path: Path, columns: tuple[str, ...]) -> Iterator[tuple[int, dict[str, str]]]:
    """Yield (line where the row starts, row) for each data row; a missing file has no rows; fail naming the missing columns."""
    if not path.is_file():
        return
    text = path.read_text(encoding="utf-8-sig")
    header = text.split("\n", 1)[0]
    if not header.strip():
        return
    reader = csv.DictReader(io.StringIO(text, newline=""), delimiter=";" if header.count(";") >= header.count(",") else ",")
    missing = [c for c in columns if c not in (reader.fieldnames or [])]
    require(not missing, path, 1, f"faltam as colunas: {', '.join(missing)} (cabeçalho esperado: {';'.join(columns)})")
    row_start = reader.line_num + 1
    for row in reader:
        if any((value or "").strip() for value in row.values() if isinstance(value, str)):
            yield row_start, {column: row.get(column) or "" for column in columns}
        row_start = reader.line_num + 1


def cell_values(cell: str) -> tuple[str, ...]:
    """The values of a cell that holds several, separated by ``|``."""
    return tuple(part.strip() for part in cell.split("|") if part.strip())


def require(condition: object, path: Path, line: int, message: str) -> None:
    if not condition:
        raise EditableTableError(f"{path.name}, linha {line}: {message}")
