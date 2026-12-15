"""The gold standard: a sample of the items a question is about, which a person reads in the document and answers, in a CSV.

The sample is drawn from every **eligible** item (the packs that would be sent and the items skipped for lack of a segment
or of a text), so a fact the segment selector missed is still in the gold standard and lowers the recall. The template
says where to look (case, variable, source) and what to fill (``campos``: the fields the question decides and, when closed,
their values), never what a model answered: a reader who sees the answer tends to confirm it. The person writes
``campo=valor`` (several joined by ``|``) or ``sem_fato``; a blank answer is left for later.
"""

import csv
import io
import random
from collections.abc import Iterable
from pathlib import Path

from run_toolkit.atomic_files import write_file_atomically
from run_toolkit.exceptions import CadeError
from case_timeline_ai_filler.cloze.item_packs import NO_SEGMENT_WITH_THE_ITEM
from case_timeline_ai_filler.packs.pack_builder import NO_SEGMENT_ON_THE_TOPIC
from case_timeline_ai_filler.reports.answer_labels import ItemKey, fields_to_answer, gold_label

GOLD_COLUMNS = ("processo", "variavel", "fonte", "campos", "resposta", "observacao")


class GoldFileError(CadeError):
    """The gold standard file has a line that cannot be read; the message names it."""


# Skipped items a person can still answer by reading the document: the selector found no segment, or the text was not extracted.
_ANSWERABLE_SKIPS = (NO_SEGMENT_ON_THE_TOPIC, NO_SEGMENT_WITH_THE_ITEM, "texto_nao_lido:")


def eligible_items(packs: Iterable[dict[str, object]], skipped: Iterable[object]) -> list[ItemKey]:
    """The items of the packs, plus the skipped ones a person can still answer (by ``Skipped``'s case_number, variable, source_ref, reason)."""
    items = [(str(p["case"]["number"]), str(p["variable"]), str(p["document"]["source_ref"])) for p in packs]  # type: ignore[index]
    return items + [(s.case_number, s.variable, s.source_ref) for s in skipped if str(s.reason).startswith(_ANSWERABLE_SKIPS)]  # type: ignore[attr-defined]


def write_gold_template(path: Path, items: list[ItemKey], *, sample_size: int, seed: int) -> list[ItemKey]:
    """A fixed random sample (the same seed and items, the same sample), sorted for reading."""
    candidates = sorted(set(items))
    sample = sorted(random.Random(seed).sample(candidates, min(sample_size, len(candidates))))
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\n")
    writer.writerow(GOLD_COLUMNS)
    writer.writerows((case, variable, source, fields_to_answer(variable), "", "") for case, variable, source in sample)
    write_file_atomically(path, buffer.getvalue().encode("utf-8"))
    return sample


def read_gold(path: Path) -> dict[ItemKey, str]:
    text = path.read_text(encoding="utf-8-sig")
    reader = csv.DictReader(io.StringIO(text, newline=""), delimiter=";" if text.split("\n", 1)[0].count(";") else ",")
    missing = [c for c in ("processo", "variavel", "fonte", "resposta") if c not in (reader.fieldnames or [])]
    if missing:
        raise GoldFileError(f"{path.name}, linha 1: faltam as colunas {', '.join(missing)}")
    gold = {}
    line = reader.line_num + 1
    for row in reader:
        answer, variable = (row["resposta"] or "").strip(), row["variavel"].strip()
        if answer:
            try:
                gold[(row["processo"].strip(), variable, row["fonte"].strip())] = gold_label(variable, answer)
            except ValueError as exc:
                raise GoldFileError(f"{path.name}, linha {line}: {exc}") from exc
        line = reader.line_num + 1
    return gold
