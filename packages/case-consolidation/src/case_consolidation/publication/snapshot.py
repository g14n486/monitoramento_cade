"""What the publication reads from the consolidated base, once: the cases and what is known of each, keyed by the number of
the principal process. Documents, movements and stages are not here: they are streamed case by case (``case_records``)."""

import sqlite3
from collections import defaultdict
from dataclasses import dataclass, field

ECONOMIC_ADVICE, REPRESENTATION = "assessoria_economica", "representacao"
REQUESTER = "requerente"
MEETING_KIND = "lista_presenca"


@dataclass(frozen=True, slots=True)
class Participation:
    entity: str
    kind: str
    relation: str
    party: str
    documents: int
    first_date: str
    last_date: str


@dataclass(slots=True)
class PublishedCase:
    row: dict  # a row of painel_caso
    parties: list[str] = field(default_factory=list)
    requesters: list[str] = field(default_factory=list)
    sectors: list[str] = field(default_factory=list)  # names of the CNAE sections the edital declares
    participations: list[Participation] = field(default_factory=list)
    dee_documents: int = 0

    @property
    def number(self) -> str:
        return self.row["processo"]

    @property
    def year(self) -> str:
        return str(self.row["ano"] or "")

    @property
    def class_key(self) -> str:
        """ac_sumario, ac_ordinario, ac_sem_rito, pp, ia, pa, tcc...: the key the dashboard's counts by class use."""
        case_class = (self.row["classe"] or "").lower()
        if case_class == "ac":
            return f"ac_{self.row['rito'] or 'sem_rito'}"
        return case_class or "sem_classe"

    def entities(self, relation: str) -> list[str]:
        return sorted({p.entity for p in self.participations if p.relation == relation})


@dataclass(frozen=True, slots=True)
class Meeting:
    number: str
    sei: str
    title: str
    date: str
    text_status: str
    url: str
    consultancies: tuple[str, ...]
    firms: tuple[str, ...]


def read_cases(consolidated: sqlite3.Connection) -> dict[str, PublishedCase]:
    consolidated.row_factory = sqlite3.Row
    cases = {row["processo"]: PublishedCase(dict(row)) for row in consolidated.execute("SELECT * FROM painel_caso ORDER BY processo")}
    for number, name, role in consolidated.execute(_PARTIES_SQL):
        cases[number].parties.append(name)
        if role == REQUESTER:
            cases[number].requesters.append(name)
    for number, sector in consolidated.execute(_SECTORS_SQL):
        cases[number].sectors.append(sector)
    for row in consolidated.execute(_PARTICIPATIONS_SQL):
        cases[row["processo"]].participations.append(Participation(*tuple(row)[1:]))
    for number, documents in consolidated.execute("SELECT processo, COUNT(*) FROM painel_documento WHERE papel_do_autor = 'dee' GROUP BY processo"):
        cases[number].dee_documents = documents
    return cases


def read_meetings(consolidated: sqlite3.Connection) -> list[Meeting]:
    entities: dict[tuple[str, str], dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for process, document, entity, kind in consolidated.execute(_MEETING_ENTITIES_SQL):
        entities[(process, document)][kind].add(entity)
    meetings = []
    for row in consolidated.execute(_MEETINGS_SQL, (MEETING_KIND,)):
        found = entities[(row["processo_origem"], row["sei"])]
        meetings.append(Meeting(row["processo"], row["sei"], row["titulo"], row["data"], row["situacao_do_texto"], row["documento_url"],
                                tuple(sorted(found["consultoria_economica"])), tuple(sorted(found["escritorio_de_direito"]))))
    return meetings


_PARTIES_SQL = """
SELECT DISTINCT c.id_sei_process_principal, pa.party_name, pa.role
FROM caso c JOIN processo p ON p.id_case = c.id_case JOIN parte pa ON pa.id_sei_process = p.id_sei_process
ORDER BY c.id_sei_process_principal, pa.party_name
"""
_SECTORS_SQL = """
SELECT DISTINCT c.id_sei_process_principal, pc.cnae_secao_nome
FROM caso c JOIN processo p ON p.id_case = c.id_case JOIN processo_cnae pc ON pc.id_sei_process = p.id_sei_process
WHERE pc.origem = 'declarado_no_edital' AND pc.cnae_secao_nome <> ''
ORDER BY 1, 2
"""
_PARTICIPATIONS_SQL = """
SELECT c.id_sei_process_principal AS processo, cp.entity_name, cp.entity_kind, cp.relation, cp.party_name, cp.documents,
       cp.first_document_date, cp.last_document_date
FROM caso_participacao cp JOIN caso c ON c.id_case = cp.id_case
WHERE cp.entity_name <> '' AND cp.relation IN ('assessoria_economica', 'representacao')
ORDER BY 1, 2
"""
_MEETINGS_SQL = """
SELECT processo, processo_origem, sei, titulo, data, situacao_do_texto, documento_url FROM painel_documento WHERE tipo = ? ORDER BY data, sei
"""
_MEETING_ENTITIES_SQL = """
SELECT p.id_sei_process, p.id_sei_document, p.entity_name, p.entity_kind
FROM participacao p JOIN ficha_documento f ON f.id_sei_process = p.id_sei_process AND f.id_sei_document = p.id_sei_document
WHERE f.document_kind = 'lista_presenca' AND p.entity_name <> ''
"""
