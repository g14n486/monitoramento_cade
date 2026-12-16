"""The two tables people edit: the stages of each class (``etapas_por_classe.csv``) and the category of each kind of document
(``categoria_por_tipo_de_documento.csv``). Read and checked here, so a slip in a line is refused with its line number.

The names in them (event types, kinds of documents, author roles) are the builder's; ``tests/test_vocabulary_between_packages.py``
checks that each one exists there.
"""

import csv
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from run_toolkit.exceptions import ExpectedError

STAGES_CSV = Path(__file__).with_name("etapas_por_classe.csv")
CATEGORIES_CSV = Path(__file__).with_name("categoria_por_tipo_de_documento.csv")
_RITES = ("", "sumario", "ordinario")


class ReferenceTableError(ExpectedError, ValueError):
    """A line of an edited table is not usable."""


@dataclass(frozen=True, slots=True)
class StageProof:
    kind: str  # evento or documento
    name: str
    value: str = ""
    author_role: str = ""


@dataclass(frozen=True, slots=True)
class Stage:
    case_class: str
    order: int
    rite: str
    name: str
    body: str
    description: str
    proofs: tuple[StageProof, ...]


def read_stages(path: Path = STAGES_CSV) -> tuple[Stage, ...]:
    stages = tuple(_stage(row, line) for line, row in _rows(path))
    _refuse_repeated_orders(stages, path)
    return stages


def read_document_categories(path: Path = CATEGORIES_CSV) -> dict[str, str]:
    categories: dict[str, str] = {}
    for line, row in _rows(path):
        kind, category = row["tipo_de_documento"].strip(), row["categoria"].strip()
        if not kind or not category or kind in categories:
            raise ReferenceTableError(f"{path.name}, linha {line}: tipo vazio, categoria vazia ou tipo repetido ({kind!r}).")
        categories[kind] = category
    return categories


def load_reference_tables(source: sqlite3.Connection) -> None:
    stages = read_stages()
    source.executemany("INSERT INTO consolidado.etapa_modelo (classe, ordem, rito, etapa, orgao, descricao) VALUES (?,?,?,?,?,?)",
                       [(s.case_class, s.order, s.rite, s.name, s.body, s.description) for s in stages])
    source.executemany("INSERT INTO consolidado.etapa_prova (classe, ordem, prova, nome, valor, papel_do_autor) VALUES (?,?,?,?,?,?)",
                       [(s.case_class, s.order, p.kind, p.name, p.value, p.author_role) for s in stages for p in s.proofs])
    source.executemany("INSERT INTO consolidado.categoria_documento (document_kind, categoria) VALUES (?,?)", read_document_categories().items())


def _rows(path: Path):
    with path.open(encoding="utf-8", newline="") as handle:
        yield from enumerate(csv.DictReader(handle, delimiter=";"), start=2)


def _stage(row: dict[str, str], line: int) -> Stage:
    where = f"etapas_por_classe.csv, linha {line}"
    if not (row["classe"] and row["ordem"].isdigit() and row["etapa"] and row["orgao"]):
        raise ReferenceTableError(f"{where}: classe, ordem (número), etapa e órgão são obrigatórios.")
    if row["rito"] not in _RITES:
        raise ReferenceTableError(f"{where}: rito {row['rito']!r} não é um de {_RITES}.")
    author_role = row["papel_do_autor"].strip()
    proofs = (*(_event_proof(name) for name in _names(row["eventos"])),
              *(StageProof("documento", name, author_role=author_role) for name in _names(row["tipos_de_documento"])))
    if not proofs:
        raise ReferenceTableError(f"{where}: a etapa {row['etapa']!r} não diz que evento ou tipo de documento a prova.")
    return Stage(row["classe"], int(row["ordem"]), row["rito"], row["etapa"], row["orgao"], row["descricao"], proofs)


def _event_proof(written: str) -> StageProof:
    """``instauracao=PA``: the event must carry that value; ``instauracao``: any value."""
    name, _, value = written.partition("=")
    return StageProof("evento", name, value)


def _names(cell: str) -> tuple[str, ...]:
    return tuple(name.strip() for name in cell.split("|") if name.strip())


def _refuse_repeated_orders(stages: tuple[Stage, ...], path: Path) -> None:
    seen: set[tuple[str, int]] = set()
    for stage in stages:
        key = (stage.case_class, stage.order)
        if key in seen:
            raise ReferenceTableError(f"{path.name}: a classe {stage.case_class} tem duas etapas de ordem {stage.order}.")
        seen.add(key)
