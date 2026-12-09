"""Storing and listing what the builder extracts from texts: observations, participations and document reading status."""

import sqlite3

from cade_core.database import database_transaction
from .case_analysis import CaseAnalysis
from cade_core.dictionaries import Dictionaries
from .entry_storage import write_case_entries
from .interested_parties import ROLE_BY_PROFILE
from .parties import ORIGIN_INTERESTED

NOT_READ = "nao_lido"
MOVEMENT_PREFIX = "movement:"


def write_entities(connection: sqlite3.Connection, dictionaries: Dictionaries) -> None:
    """Snapshot of the dictionary entities; stale ones are dropped only when no participation still points to them."""
    with database_transaction(connection):
        connection.executemany(
            "INSERT INTO case_timeline_entities (name, kind, aliases, domains, people) VALUES (?,?,?,?,?)"
            " ON CONFLICT (name) DO UPDATE SET kind = excluded.kind, aliases = excluded.aliases, domains = excluded.domains, people = excluded.people",
            [(e.name, e.kind, "|".join(e.aliases), "|".join(e.domains), "|".join(e.people)) for e in dictionaries.entities])
        names = [e.name for e in dictionaries.entities]
        connection.execute(
            f"DELETE FROM case_timeline_entities WHERE name NOT IN ({','.join('?' * len(names)) or 'NULL'})"
            " AND name NOT IN (SELECT entity_name FROM case_timeline_participations WHERE entity_name IS NOT NULL)", names)


def replace_case_results(connection: sqlite3.Connection, build_id: str, case_id: int, analysis: CaseAnalysis) -> None:
    """Swap every derived row of one case in one transaction, parents (documents, parties) before the rows that point at them."""
    with database_transaction(connection):
        write_case_entries(connection, build_id, case_id, analysis.entries)
        connection.execute("DELETE FROM case_timeline_documents WHERE case_id = ?", (case_id,))
        connection.execute("DELETE FROM case_timeline_parties WHERE case_id = ?", (case_id,))
        _insert_documents(connection, case_id, analysis)
        _insert_parties(connection, case_id, analysis)
        _insert_observations(connection, case_id, analysis)
        _insert_participations(connection, case_id, analysis)


def _insert_documents(connection: sqlite3.Connection, case_id: int, analysis: CaseAnalysis) -> None:
    connection.executemany(
        "INSERT INTO case_timeline_documents (case_id, source_ref, sei_document_id, document_kind, title, document_date, text_status, pages) VALUES (?,?,?,?,?,?,?,?)",
        [(case_id, d.source_ref, d.sei_document_id, d.kind, d.title, d.date, d.text.status if d.text else NOT_READ, len(d.text.pages) if d.text else 0)
         for d in analysis.documents])


def _insert_parties(connection: sqlite3.Connection, case_id: int, analysis: CaseAnalysis) -> None:
    role, why = ROLE_BY_PROFILE[analysis.profile]
    connection.executemany(
        "INSERT INTO case_timeline_parties (case_id, name, origin, role, role_basis) VALUES (?,?,?,?,?)",
        [(case_id, p.name, p.origin, role if p.origin == ORIGIN_INTERESTED else "", f"hipotese: {why}" if p.origin == ORIGIN_INTERESTED else "")
         for p in analysis.parties])


def _insert_observations(connection: sqlite3.Connection, case_id: int, analysis: CaseAnalysis) -> None:
    for o in analysis.observations:
        cursor = connection.execute(
            "INSERT INTO case_timeline_observations (case_id, kind, value, document_ref, page, subject_party, subject_basis, candidates_scope, matched_text,"
            " context, extractor_id, extractor_status) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (case_id, o.kind, o.value, o.source_ref, o.page, o.subject or None, o.subject_basis, o.candidates_scope, o.matched_text, o.context,
             o.extractor_id, o.extractor_status))
        connection.executemany("INSERT INTO case_timeline_observation_candidates (observation_id, case_id, party_name) VALUES (?,?,?)",
                               [(cursor.lastrowid, case_id, name) for name in o.candidates])


def _insert_participations(connection: sqlite3.Connection, case_id: int, analysis: CaseAnalysis) -> None:
    connection.executemany(
        "INSERT INTO case_timeline_participations (case_id, entity_name, person_name, person_oab, relation, role, party_name, party_basis, matched_by,"
        " matched_text, evidence_strength, document_ref, movement_ref, page, effective_date, referenced_process, applies_to_case, context)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [(case_id, p.entity_name, p.person_name, p.person_oab, p.relation, p.role, p.party_name, p.party_basis, p.matched_by, p.matched_text,
          p.evidence_strength, None if p.source_ref.startswith(MOVEMENT_PREFIX) else p.source_ref,
          p.source_ref if p.source_ref.startswith(MOVEMENT_PREFIX) else None, p.page, p.effective_date, p.referenced_process, int(p.applies_to_case), p.context)
         for p in analysis.participations])


_LIST_OBSERVATIONS = """
SELECT c.formatted_number AS case_number, o.observation_id, o.kind, o.value, d.sei_document_id, d.title AS document_title, o.page,
       o.subject_party AS subject, o.subject_basis, o.candidates_scope, o.matched_text, o.context, o.extractor_id, o.extractor_status,
       (SELECT group_concat(party_name, '|') FROM case_timeline_observation_candidates k WHERE k.observation_id = o.observation_id) AS candidates
FROM case_timeline_observations o JOIN cases c USING (case_id)
JOIN case_timeline_documents d ON d.case_id = o.case_id AND d.source_ref = o.document_ref
"""
_LIST_PARTICIPATIONS = """
SELECT c.formatted_number AS case_number, p.entity_name, p.person_name, p.person_oab, p.relation, p.role, p.party_name AS beneficiary_party,
       p.party_basis AS beneficiary_basis, p.matched_by, p.matched_text, p.evidence_strength, COALESCE(d.sei_document_id, '') AS sei_document_id,
       COALESCE(d.title, p.movement_ref) AS source_title, p.effective_date, p.page, p.movement_ref, p.referenced_process, p.applies_to_case, p.context
FROM case_timeline_participations p JOIN cases c USING (case_id)
LEFT JOIN case_timeline_documents d ON d.case_id = p.case_id AND d.source_ref = p.document_ref
"""


def list_observations(connection: sqlite3.Connection, *, normalized_number: str = "", kind: str = "", sei_document_id: str = "",
                      unattributed_only: bool = False) -> list[dict[str, object]]:
    conditions, parameters = _conditions((("c.normalized_number", normalized_number), ("o.kind", kind), ("d.sei_document_id", sei_document_id)))
    if unattributed_only:
        conditions.append("o.subject_party IS NULL")
    rows = connection.execute(_LIST_OBSERVATIONS + _where(conditions) + " ORDER BY c.normalized_number, d.sei_document_id, o.page, o.kind, o.value", parameters)
    return [{**dict(row), "subject": row["subject"] or "", "candidates": row["candidates"].split("|") if row["candidates"] else []} for row in rows]


def list_participations(connection: sqlite3.Connection, *, normalized_number: str = "", entity_name: str = "", sei_document_id: str = "",
                        beneficiary_party: str = "", relation: str = "") -> list[dict[str, object]]:
    conditions, parameters = _conditions((("c.normalized_number", normalized_number), ("p.entity_name", entity_name),
                                          ("d.sei_document_id", sei_document_id), ("p.party_name", beneficiary_party), ("p.relation", relation)))
    rows = connection.execute(_LIST_PARTICIPATIONS + _where(conditions) + " ORDER BY c.normalized_number, p.entity_name, p.effective_date, p.document_ref, p.page", parameters)
    return [dict(row) for row in rows]


def _conditions(pairs: tuple[tuple[str, str], ...]) -> tuple[list[str], list[str]]:
    wanted = [(column, value) for column, value in pairs if value]
    return [f"{column} = ?" for column, _ in wanted], [value for _, value in wanted]


def _where(conditions: list[str]) -> str:
    return " WHERE " + " AND ".join(conditions) if conditions else ""
