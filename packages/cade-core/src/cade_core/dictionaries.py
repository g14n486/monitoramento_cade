"""Editable dictionaries (CSV) of third parties: law firms and economic consultancies.

Companies (parties of a case, their CNAEs) are deliberately not here: they live in the database.

Shared by every stage: the files live outside the code, in the folder ``paths.dict`` of config.toml (``dict/``),
so a non-technical person can fill them in a spreadsheet. One file per kind of third party, named after what
it holds. A missing folder or file means an empty dictionary. Mistakes are reported with file and line, in
plain Portuguese, and stop the run: a silently ignored line would hide a participation.

Columns are separated by ``;`` (what Excel in Portuguese saves) or ``,``; several values in one cell are
separated by ``|``. The third party is identified by its name; the file it is in says what kind it is.
"""

import csv
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from .exceptions import CadeError
from .text_matching import normalize_for_matching

LAW_FIRMS_FILE = "escritorios_de_direito.csv"
ECONOMIC_CONSULTANCIES_FILE = "consultorias_economicas.csv"
KIND_LAW_FIRM = "escritorio_de_direito"
KIND_ECONOMIC_CONSULTANCY = "consultoria_economica"
KIND_BY_FILE = {LAW_FIRMS_FILE: KIND_LAW_FIRM, ECONOMIC_CONSULTANCIES_FILE: KIND_ECONOMIC_CONSULTANCY}
CNAE_FORMATS = (re.compile(r"^(\d{4})-(\d)/(\d{2})$"), re.compile(r"^(\d{2})\.(\d{2})-(\d)-(\d{2})$"))
_DOMAIN = re.compile(r"^(?:[a-z0-9-]+\.)+[a-z]{2,}$")
_FIRM_COLUMNS = ("nome", "apelidos", "dominios", "pessoas")


class DictionaryError(CadeError):
    """A dictionary file has a mistake the person editing it can fix."""


@dataclass(frozen=True, slots=True)
class Entity:
    """A law firm or an economic consultancy, with the e-mail domains and the people known to work for it."""

    name: str
    kind: str
    aliases: tuple[str, ...] = ()
    domains: tuple[str, ...] = ()
    people: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Dictionaries:
    entities: tuple[Entity, ...] = ()
    fingerprint: str = ""

    def entity_called(self, text: str) -> Entity | None:
        """The entity whose name or alias is ``text`` (accents and case ignored), or None."""
        wanted = normalize_for_matching(text.strip())
        return next((e for e in self.entities if wanted in {normalize_for_matching(n) for n in (e.name, *e.aliases)}), None)


def load_dictionaries(directory: Path) -> Dictionaries:
    entities = tuple(entity for file_name, kind in KIND_BY_FILE.items() for entity in _read_firms(directory / file_name, kind))
    _require_unique_names(entities)
    return Dictionaries(entities, hashlib.sha256(repr(entities).encode("utf-8")).hexdigest())


def normalize_cnae(text: str) -> str | None:
    """``4711-3/02`` for either accepted spelling, or None when the text is not a CNAE subclass."""
    value = text.strip()
    if CNAE_FORMATS[0].match(value):
        return value
    if match := CNAE_FORMATS[1].match(value):
        return f"{match[1]}{match[2]}-{match[3]}/{match[4]}"
    return None


def _read_firms(path: Path, kind: str):
    for line, row in _read_rows(path, _FIRM_COLUMNS):
        _require(row["nome"].strip(), path, line, "informe o nome")
        domains = tuple(d.lower() for d in _values(row["dominios"]))
        for domain in domains:
            _require(_DOMAIN.match(domain), path, line, f"domínio inválido '{domain}' (escreva só a parte depois do @, ex.: lca.com.br)")
        people = _values(row["pessoas"])
        for person in people:
            _require(len(person.split()) >= 2, path, line, f"informe o nome completo (nome e sobrenome) da pessoa, recebido '{person}'")
        yield Entity(row["nome"].strip(), kind, _values(row["apelidos"]), domains, people)


def _require_unique_names(entities: tuple[Entity, ...]) -> None:
    seen: dict[str, str] = {}
    for entity in entities:
        key = normalize_for_matching(entity.name)
        if key in seen:
            raise DictionaryError(f"'{entity.name}' aparece mais de uma vez (também como '{seen[key]}'); cada nome vale uma única linha, em um único arquivo")
        seen[key] = entity.name


def _read_rows(path: Path, columns: tuple[str, ...]):
    """Yield (line number, row) for each data row; fail naming the missing columns."""
    if not path.is_file():
        return
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    if not lines:
        return
    delimiter = ";" if lines[0].count(";") >= lines[0].count(",") else ","
    reader = csv.DictReader(lines, delimiter=delimiter)
    missing = [c for c in columns if c not in (reader.fieldnames or [])]
    _require(not missing, path, 1, f"faltam as colunas: {', '.join(missing)} (cabeçalho esperado: {';'.join(columns)})")
    for line, row in enumerate(reader, start=2):
        if any((value or "").strip() for value in row.values()):
            yield line, {column: row.get(column) or "" for column in columns}


def _values(cell: str) -> tuple[str, ...]:
    return tuple(part.strip() for part in cell.split("|") if part.strip())


def _require(condition: object, path: Path, line: int, message: str) -> None:
    if not condition:
        raise DictionaryError(f"{path.name}, linha {line}: {message}")
