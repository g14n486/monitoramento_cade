"""Editable dictionaries (CSV) of third parties: law firms and economic consultancies.

Companies (parties of a case, their CNAEs) are deliberately not here: they live in the database.

Shared by every stage: the files live outside the code, in the folder ``paths.dict`` of config.toml (``dict/``),
so a non-technical person can fill them in a spreadsheet. One file per kind of third party, named after what
it holds. A missing folder or file means an empty dictionary. Mistakes are reported with file and line, in
plain Portuguese, and stop the run: a silently ignored line would hide a participation.

The CSV format and its error messages are those of ``editable_tables``. The third party is identified by its
name; the file it is in says what kind it is.
"""

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from case_timeline_builder.domain.editable_tables import EditableTableError, cell_values, read_rows, require
from text_tools.text_matching import normalize_for_matching

LAW_FIRMS_FILE = "escritorios_de_direito.csv"
ECONOMIC_CONSULTANCIES_FILE = "consultorias_economicas.csv"
SEARCH_TERMS_FILES = ("termos_de_rito.csv", "termos_de_fases.csv")
ANALYSIS_TOPICS_FILE = "termos_de_analise.csv"  # topics to follow over time (the relevant market); they never drive a rule or an AI pack
CNAE_SECTIONS_FILE = "setores_cnae.csv"
CNAE_SUBCLASSES_FILE = "cnae_subclasses.csv"  # the official table (IBGE/Concla), see dict/README.md
_SUBCLASS_COLUMNS = ("subclasse", "descricao", "divisao", "secao")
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


DictionaryError = EditableTableError  # a dictionary file has a mistake the person editing it can fix


@dataclass(frozen=True, slots=True)
class Entity:
    """A law firm or an economic consultancy, with the e-mail domains and the people known to work for it."""

    name: str
    kind: str
    aliases: tuple[str, ...] = ()
    domains: tuple[str, ...] = ()
    people: tuple[str, ...] = ()

    def terms(self) -> dict[str, tuple[str, ...]]:
        """The terms that find the entity besides its name, by kind: ``apelido``, ``dominio``, ``pessoa``."""
        return {"apelido": self.aliases, "dominio": self.domains, "pessoa": self.people}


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
    cnae_subclasses: frozenset[str] = frozenset()  # every official subclass, as 4711-3/02; empty when the table is absent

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
    """Each file may be absent (an empty list), but not the folder: a wrong path would silently empty every dictionary-based result."""
    if not directory.is_dir():
        raise DictionaryError(f"Pasta de dicionários não encontrada: {directory} (o caminho [paths] dict é relativo ao arquivo de configuração)")
    entities = tuple(entity for file_name, kind in KIND_BY_FILE.items() for entity in _read_firms(directory / file_name, kind))
    _require_unique_names(entities)
    topics = tuple(topic for file_name in SEARCH_TERMS_FILES for topic in _read_topics(directory / file_name))
    sectors = tuple(_read_sections(directory / CNAE_SECTIONS_FILE))
    deadlines = tuple(_read_deadlines(directory / LEGAL_DEADLINES_FILE))
    analysis_topics = tuple(_read_topics(directory / ANALYSIS_TOPICS_FILE))
    subclasses = frozenset(_read_subclasses(directory / CNAE_SUBCLASSES_FILE))
    fingerprint = hashlib.sha256(repr((entities, topics, sectors, deadlines, analysis_topics, sorted(subclasses))).encode("utf-8")).hexdigest()
    return Dictionaries(entities, topics, fingerprint, sectors, deadlines, analysis_topics, subclasses)


def normalize_cnae(text: str) -> str | None:
    """``4711-3/02`` for either accepted spelling, or None when the text is not a CNAE subclass."""
    value = text.strip()
    if CNAE_FORMATS[0].match(value):
        return value
    if match := CNAE_FORMATS[1].match(value):
        return f"{match[1]}{match[2]}-{match[3]}/{match[4]}"
    return None


def _read_firms(path: Path, kind: str):
    for line, row in read_rows(path, _FIRM_COLUMNS):
        require(row["nome"].strip(), path, line, "informe o nome")
        domains = tuple(d.lower() for d in cell_values(row["dominios"]))
        for domain in domains:
            require(_DOMAIN.match(domain), path, line, f"domínio inválido '{domain}' (escreva só a parte depois do @, ex.: lca.com.br)")
        people = cell_values(row["pessoas"])
        for person in people:
            require(len(person.split()) >= 2, path, line, f"informe o nome completo (nome e sobrenome) da pessoa, recebido '{person}'")
        yield Entity(row["nome"].strip(), kind, cell_values(row["apelidos"]), domains, people)


def _read_topics(path: Path):
    for line, row in read_rows(path, _TERM_COLUMNS):
        require(row["assunto"].strip(), path, line, "informe o assunto")
        terms = cell_values(row["termos"])
        require(terms, path, line, "informe ao menos um termo")
        yield SearchTopic(row["assunto"].strip(), terms, cell_values(row["tipos_de_documento"]))


def _read_deadlines(path: Path):
    for line, row in read_rows(path, _DEADLINE_COLUMNS):
        require(row["chave"].strip(), path, line, "informe a chave")
        require(row["dias"].strip().isdigit() and int(row["dias"]) > 0, path, line, "dias é um número inteiro positivo")
        require(row["base_legal"].strip(), path, line, "informe a base legal (norma e dispositivo) de onde vem o prazo")
        yield LegalDeadline(row["chave"].strip(), int(row["dias"]), row["base_legal"].strip())


def _read_sections(path: Path):
    taken: list[CnaeSection] = []
    for line, row in read_rows(path, _SECTION_COLUMNS):
        require(row["secao"].strip() and row["nome"].strip(), path, line, "informe a seção e o nome")
        require(row["divisao_de"].strip().isdigit() and row["divisao_ate"].strip().isdigit(), path, line, "divisao_de e divisao_ate são números de dois dígitos (ex.: 10 e 33)")
        section = CnaeSection(row["secao"].strip(), row["nome"].strip(), int(row["divisao_de"]), int(row["divisao_ate"]))
        require(section.division_from <= section.division_to, path, line, "divisao_de não pode ser maior que divisao_ate")
        clash = next((t for t in taken if t.division_from <= section.division_to and section.division_from <= t.division_to), None)
        require(clash is None, path, line, f"as divisões se sobrepõem às da seção {clash.section if clash else ''}")
        taken.append(section)
        yield section


def _read_subclasses(path: Path):
    for line, row in read_rows(path, _SUBCLASS_COLUMNS):
        code = row["subclasse"].strip()
        require(CNAE_FORMATS[0].fullmatch(code) is not None, path, line, "a subclasse se escreve 4711-3/02")
        yield code


def _require_unique_names(entities: tuple[Entity, ...]) -> None:
    seen: dict[str, str] = {}
    for entity in entities:
        key = normalize_for_matching(entity.name)
        if key in seen:
            raise DictionaryError(f"'{entity.name}' aparece mais de uma vez (também como '{seen[key]}'); cada nome vale uma única linha, em um único arquivo")
        seen[key] = entity.name
