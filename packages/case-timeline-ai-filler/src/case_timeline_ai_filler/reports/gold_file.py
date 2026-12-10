"""The gold standard: a sample of items a person reads in the document and answers, written to a CSV.

The template carries only where to look (case, variable, source), never what a model answered: a reader who sees the
answer tends to confirm it. The person writes ``campo=valor`` (several joined by ``|``, e.g. ``autor=sg|rito=ordinario``), or
``sem_fato`` when the document does not state it; a blank line is left for later.
"""

import csv
import io
import random
from pathlib import Path

from run_toolkit.atomic_files import write_file_atomically
from run_toolkit.exceptions import CadeError
from case_timeline_ai_filler.reports.answer_labels import NO_FACT, ItemKey, fact_label, item_of

GOLD_COLUMNS = ("processo", "variavel", "fonte", "resposta", "observacao")


class GoldFileError(CadeError):
    """The gold standard file has a line that cannot be read; the message names it."""


def write_gold_template(path: Path, proposals: list[dict[str, object]], *, sample_size: int, seed: int) -> list[ItemKey]:
    """A fixed random sample of the items answered (the same seed, the same sample), sorted for reading."""
    items = sorted({item_of(p) for p in proposals})
    sample = sorted(random.Random(seed).sample(items, min(sample_size, len(items))))
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\n")
    writer.writerow(GOLD_COLUMNS)
    writer.writerows((case, variable, source, "", "") for case, variable, source in sample)
    write_file_atomically(path, buffer.getvalue().encode("utf-8"))
    return sample


def read_gold(path: Path) -> dict[ItemKey, str]:
    text = path.read_text(encoding="utf-8-sig")
    reader = csv.DictReader(io.StringIO(text, newline=""), delimiter=";")
    missing = [c for c in GOLD_COLUMNS[:4] if c not in (reader.fieldnames or [])]
    if missing:
        raise GoldFileError(f"{path.name}, linha 1: faltam as colunas {', '.join(missing)}")
    gold = {}
    line = reader.line_num + 1
    for row in reader:
        answer = (row["resposta"] or "").strip()
        if answer:
            gold[(row["processo"].strip(), row["variavel"].strip(), row["fonte"].strip())] = _label(answer, path, line)
        line = reader.line_num + 1
    return gold


def _label(answer: str, path: Path, line: int) -> str:
    if answer == NO_FACT:
        return NO_FACT
    fields = {}
    for part in answer.split("|"):
        name, equals, value = part.partition("=")
        if not equals or not name.strip() or not value.strip():
            raise GoldFileError(f"{path.name}, linha {line}: escreva campo=valor (vários separados por |) ou {NO_FACT}; recebido '{answer}'")
        fields[name.strip()] = value.strip()
    return fact_label(fields)
