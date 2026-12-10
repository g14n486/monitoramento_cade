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

from run_toolkit.exceptions import CadeError
from text_tools.text_matching import normalize_for_matching

LAW_FIRMS_FILE = "escritorios_de_direito.csv"
ECONOMIC_CONSULTANCIES_FILE = "consultorias_economicas.csv"
SEARCH_TERMS_FILES = ("termos_de_rito.csv", "termos_de_fases.csv")
ANALYSIS_TOPICS_FILE = "termos_de_analise.csv"  # topics to follow over time (the relevant market); they never drive a rule or an AI pack
CNAE_SECTIONS_FILE = "setores_cnae.csv"
LEGAL_DEADLINES_FILE = "prazos_legais.csv"
KIND_LAW_FIRM = "escritorio_de_direito"
KIND_ECONOMIC_CONSULTANCY = "consultoria_economica"
KIND_BY_FILE = {LAW_FIRMS_FILE: KIND_LAW_FIRM, ECONOMIC_CONSULTANCIES_FILE: KIND_ECONOMIC_CONSULTANCY}
CNAE_FORMATS = (re.compile(r"^(\d{4})-(\d)/(\d{2})$"), re.compile(r"^(\d{2})\.(\d{2})-(\d)-(\d{2})$"))
_DOMAIN = re.compile(r"^(?:[a-z0-9-]+\.)+[a-z]{2,}$")
_FIRM_COLUMNS = ("nome", "apelidos", "dominios", "pessoas")
_TERM_COLUMNS = ("assunto", "termos", "tipos_de_documento")
_SECTION_COLUMNS = ("secao", "nome", "divisao_de", "divisao_ate")
_DEADLINE_COLUMNS = ("chave", "dias", "base_legal")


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
class SearchTopic:
    """Words that suggest a subject (``rito_ordinario``, ``instauracao``...) when found in a text.

    ``document_kinds`` limits where to look; empty means every document. A topic only *points* at a place to
    check: it proves nothing by itself.
    """

    subject: str
    terms: tuple[str, ...]
    document_kinds: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class CnaeSection:
    """A CNAE section (economic sector) and the divisions, the first two digits of a CNAE, that belong to it."""

    section: str
    name: str
    division_from: int
    division_to: int


@dataclass(frozen=True, slots=True)
class LegalDeadline:
    """A deadline the law sets, in days, with the provision it comes from: a deadline nobody can trace to a norm is not accepted."""

    key: str
    days: int
    legal_basis: str


@dataclass(frozen=True, slots=True)
class Dictionaries:
    entities: tuple[Entity, ...] = ()
    topics: tuple[SearchTopic, ...] = ()
    fingerprint: str = ""
    sectors: tuple[CnaeSection, ...] = ()
    legal_deadlines: tuple[LegalDeadline, ...] = ()
    analysis_topics: tuple[SearchTopic, ...] = ()

    def sector_of(self, cnae: str) -> CnaeSection | None:
        """The section whose divisions hold this CNAE, or None when it is not a CNAE or no section claims it."""
        normalized = normalize_cnae(cnae)
        division = int(normalized[:2]) if normalized else None
        return next((s for s in self.sectors if division is not None and s.division_from <= division <= s.division_to), None)

    def entity_called(self, text: str) -> Entity | None:
        """The entity whose name or alias is ``text`` (accents and case ignored), or None."""
        wanted = normalize_for_matching(text.strip())
        return next((e for e in self.entities if wanted in {normalize_for_matching(n) for n in (e.name, *e.aliases)}), None)


def load_dictionaries(directory: Path) -> Dictionaries:
    entities = tuple(entity for file_name, kind in KIND_BY_FILE.items() for entity in _read_firms(directory / file_name, kind))
    _require_unique_names(entities)
    topics = tuple(topic for file_name in SEARCH_TERMS_FILES for topic in _read_topics(directory / file_name))
    sectors = tuple(_read_sections(directory / CNAE_SECTIONS_FILE))
    deadlines = tuple(_read_deadlines(directory / LEGAL_DEADLINES_FILE))
    analysis_topics = tuple(_read_topics(directory / ANALYSIS_TOPICS_FILE))
    return Dictionaries(entities, topics, hashlib.sha256(repr((entities, topics, sectors, deadlines, analysis_topics)).encode("utf-8")).hexdigest(), sectors, deadlines,
                        analysis_topics)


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


def _read_topics(path: Path):
    for line, row in _read_rows(path, _TERM_COLUMNS):
        _require(row["assunto"].strip(), path, line, "informe o assunto")
        terms = _values(row["termos"])
        _require(terms, path, line, "informe ao menos um termo")
        yield SearchTopic(row["assunto"].strip(), terms, _values(row["tipos_de_documento"]))


def _read_deadlines(path: Path):
    for line, row in _read_rows(path, _DEADLINE_COLUMNS):
        _require(row["chave"].strip(), path, line, "informe a chave")
        _require(row["dias"].strip().isdigit() and int(row["dias"]) > 0, path, line, "dias é um número inteiro positivo")
        _require(row["base_legal"].strip(), path, line, "informe a base legal (norma e dispositivo) de onde vem o prazo")
        yield LegalDeadline(row["chave"].strip(), int(row["dias"]), row["base_legal"].strip())


def _read_sections(path: Path):
    taken: list[CnaeSection] = []
    for line, row in _read_rows(path, _SECTION_COLUMNS):
        _require(row["secao"].strip() and row["nome"].strip(), path, line, "informe a seção e o nome")
        _require(row["divisao_de"].strip().isdigit() and row["divisao_ate"].strip().isdigit(), path, line, "divisao_de e divisao_ate são números de dois dígitos (ex.: 10 e 33)")
        section = CnaeSection(row["secao"].strip(), row["nome"].strip(), int(row["divisao_de"]), int(row["divisao_ate"]))
        _require(section.division_from <= section.division_to, path, line, "divisao_de não pode ser maior que divisao_ate")
        clash = next((t for t in taken if t.division_from <= section.division_to and section.division_from <= t.division_to), None)
        _require(clash is None, path, line, f"as divisões se sobrepõem às da seção {clash.section if clash else ''}")
        taken.append(section)
        yield section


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
