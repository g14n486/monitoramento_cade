"""Storing and listing what the builder extracts from texts: observations, participations and document reading status."""

import dataclasses
import sqlite3

from case_timeline_builder.extraction.redaction import redact_email_users

from case_timeline_builder.domain.author_roles import author_role
from cade_case_store.database import database_transaction
from case_timeline_builder.analysis.case_analysis import CaseAnalysis
from case_timeline_builder.analysis.case_summary import CaseSummary
from case_timeline_builder.events.state_intervals import state_intervals
from case_timeline_builder.domain.dictionaries import Dictionaries
from case_timeline_builder.storage.entry_storage import write_case_entries
from case_timeline_builder.storage.participation_candidates import insert_candidates
from case_timeline_builder.extraction.parties.interested_parties import grantor_role_and_basis, party_role_and_basis
from case_timeline_builder.extraction.parties.party_companies import company_roots
from case_timeline_builder.extraction.parties.party_roles import latest_role_by_party
from case_timeline_builder.extraction.parties.parties import ORIGIN_INTERESTED, party_key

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


def replace_case_results(connection: sqlite3.Connection, build_id: str, case_id: int, analysis: CaseAnalysis, summary: CaseSummary | None = None) -> None:
    """Swap every derived row of one case in one transaction, parents (documents, parties) before the rows that point at them."""
    with database_transaction(connection):
        write_case_entries(connection, build_id, case_id, analysis.entries)
        connection.execute("DELETE FROM case_timeline_events WHERE case_id = ?", (case_id,))  # also the ones with no document (cadastral type, movements)
        connection.execute("DELETE FROM case_timeline_participations WHERE case_id = ?", (case_id,))  # also the ones read from movements
        connection.execute("DELETE FROM case_timeline_documents WHERE case_id = ?", (case_id,))
        connection.execute("DELETE FROM case_timeline_parties WHERE case_id = ?", (case_id,))
        connection.execute("DELETE FROM case_timeline_document_signatures WHERE case_id = ?", (case_id,))
        _insert_documents(connection, case_id, analysis)
        _insert_signatures(connection, case_id, analysis)
        _insert_parties(connection, case_id, analysis)
        _insert_party_roles(connection, case_id, analysis)
        _insert_party_companies(connection, case_id, analysis)
        _insert_observations(connection, case_id, analysis)
        _insert_participations(connection, case_id, analysis)
        _insert_citations(connection, case_id, analysis)
        _insert_citation_mentions(connection, case_id, analysis)
        _insert_topic_passages(connection, case_id, analysis)
        _insert_events(connection, case_id, analysis)
        _insert_context_checks(connection, case_id, analysis)
        _replace_summary(connection, case_id, summary)
        _replace_state_intervals(connection, case_id, analysis)


def _replace_state_intervals(connection: sqlite3.Connection, case_id: int, analysis: CaseAnalysis) -> None:
    connection.execute("DELETE FROM case_timeline_state_intervals WHERE case_id = ?", (case_id,))
    connection.executemany(
        "INSERT INTO case_timeline_state_intervals (case_id, attribute, value, valid_from, valid_to, basis_event, sei_document_id) VALUES (?,?,?,?,?,?,?)",
        [(case_id, i.attribute, i.value, i.valid_from, i.valid_to, i.basis_event, i.sei_document_id) for i in state_intervals([e.as_row() for e in analysis.events])])


def _replace_summary(connection: sqlite3.Connection, case_id: int, summary: CaseSummary | None) -> None:
    connection.execute("DELETE FROM case_timeline_case_summary WHERE case_id = ?", (case_id,))
    if summary is None:
        return
    columns = [field.name for field in dataclasses.fields(summary)]
    connection.execute(f"INSERT INTO case_timeline_case_summary (case_id, {', '.join(columns)}) VALUES ({', '.join('?' * (len(columns) + 1))})",
                       (case_id, *(getattr(summary, name) for name in columns)))


def _insert_documents(connection: sqlite3.Connection, case_id: int, analysis: CaseAnalysis) -> None:
    connection.executemany(
        "INSERT INTO case_timeline_documents (case_id, source_ref, sei_document_id, document_kind, title, document_date, text_status, pages, author_role, text_extractor)"
        " VALUES (?,?,?,?,?,?,?,?,?,?)",
        [(case_id, d.source_ref, d.sei_document_id, d.kind, d.title, d.date, d.text.status if d.text else NOT_READ, len(d.text.pages) if d.text else 0, author_role(d.unit),
          d.text.extractor if d.text else "") for d in analysis.documents])


def _insert_signatures(connection: sqlite3.Connection, case_id: int, analysis: CaseAnalysis) -> None:
    connection.executemany(
        "INSERT INTO case_timeline_document_signatures (case_id, sei_document_id, position, signed_at, unit, signer, role) VALUES (?,?,?,?,?,?,?)",
        [(case_id, s.sei_document_id, s.position, s.signed_at, s.unit, s.signer, s.role) for s in analysis.signatures])


def _insert_parties(connection: sqlite3.Connection, case_id: int, analysis: CaseAnalysis) -> None:
    proven = latest_role_by_party(analysis.party_roles)
    rows = []
    for party in analysis.parties:
        if party.origin == ORIGIN_INTERESTED:
            role, basis, _ = party_role_and_basis(analysis.profile, party.name, proven)
        else:
            role, basis = grantor_role_and_basis(party.name, proven)
        rows.append((case_id, party.name, party.origin, role, basis, party_key(party.name)))
    connection.executemany("INSERT INTO case_timeline_parties (case_id, name, origin, role, role_basis, name_key) VALUES (?,?,?,?,?,?)", rows)


def _insert_party_companies(connection: sqlite3.Connection, case_id: int, analysis: CaseAnalysis) -> None:
    known = {party.name for party in analysis.parties}
    connection.executemany("INSERT INTO case_timeline_party_companies (case_id, party_name, cnpj_root) VALUES (?,?,?)",
                           [(case_id, name, root) for name, root in company_roots(analysis.observations).items() if name in known])


def _insert_citations(connection: sqlite3.Connection, case_id: int, analysis: CaseAnalysis) -> None:
    connection.executemany(
        "INSERT INTO case_timeline_case_citations (case_id, cited_process, document_ref, kind, first_page, mentions) VALUES (?,?,?,?,?,?)",
        [(case_id, c.cited_process, c.document_ref, c.kind, c.first_page, c.mentions) for c in analysis.citations])


def _insert_citation_mentions(connection: sqlite3.Connection, case_id: int, analysis: CaseAnalysis) -> None:
    connection.executemany(
        "INSERT INTO case_timeline_citation_mentions (case_id, cited_process, document_ref, page, position, in_footnote, footnote_number, cited_class,"
        " class_basis, excerpt, marker_excerpt) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        [(case_id, m.cited_process, m.document_ref, m.page, m.position, int(m.in_footnote), m.footnote_number, m.cited_class, m.class_basis,
          redact_email_users(m.excerpt), redact_email_users(m.marker_excerpt)) for m in analysis.citation_mentions])


def _insert_topic_passages(connection: sqlite3.Connection, case_id: int, analysis: CaseAnalysis) -> None:
    connection.executemany("INSERT INTO case_timeline_topic_passages (case_id, document_ref, page, subject, hits) VALUES (?,?,?,?,?)",
                           [(case_id, p.document_ref, p.page, p.subject, p.hits) for p in analysis.topic_passages])


def _insert_party_roles(connection: sqlite3.Connection, case_id: int, analysis: CaseAnalysis) -> None:
    connection.executemany(
        "INSERT OR IGNORE INTO case_timeline_party_roles (case_id, party_name, role, document_ref, effective_date, page, excerpt) VALUES (?,?,?,?,?,?,?)",
        [(case_id, r.party_name, r.role, r.source_ref, r.effective_date, r.page, r.excerpt) for r in analysis.party_roles])


def _insert_observations(connection: sqlite3.Connection, case_id: int, analysis: CaseAnalysis) -> None:
    for o in analysis.observations:
        cursor = connection.execute(
            "INSERT INTO case_timeline_observations (case_id, kind, value, document_ref, page, subject_party, subject_basis, candidates_scope, matched_text,"
            " context, extractor_id, extractor_status, observation_key) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (case_id, o.kind, o.value, o.source_ref, o.page, o.subject or None, o.subject_basis, o.candidates_scope, o.matched_text, o.context,
             o.extractor_id, o.extractor_status, o.item_key))
        connection.executemany("INSERT INTO case_timeline_observation_candidates (observation_id, case_id, party_name) VALUES (?,?,?)",
                               [(cursor.lastrowid, case_id, name) for name in o.candidates])


def _insert_events(connection: sqlite3.Connection, case_id: int, analysis: CaseAnalysis) -> None:
    connection.executemany(
        "INSERT INTO case_timeline_events (case_id, event_type, occurred_on, date_basis, attribute, from_value, to_value, source_kind, document_ref,"
        " movement_ref, page, excerpt, trigger_id, trigger_status, evidence_strength, invalidated_by, invalidated_at, event_key) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [(case_id, e.event_type, e.occurred_on, e.date_basis, e.attribute, e.from_value, e.to_value, e.source_kind,
          e.source_ref if e.source_ref.startswith("protocol:") else None, e.source_ref if e.source_ref.startswith(MOVEMENT_PREFIX) else None,
          e.page, e.excerpt, e.trigger_id, e.trigger_status, e.evidence_strength, e.invalidated_by, e.invalidated_at, e.item_key) for e in analysis.events])


def _insert_context_checks(connection: sqlite3.Connection, case_id: int, analysis: CaseAnalysis) -> None:
    """The checks go with the documents they point at (deleted with them above); two unowned observations sharing a key share their check."""
    connection.executemany(
        "INSERT OR IGNORE INTO case_timeline_checks (case_id, item_kind, item_key, document_ref, page, check_id, result, detail) VALUES (?,?,?,?,?,?,?,?)",
        [(case_id, c.item_kind, c.item_key, c.document_ref, c.page, c.check_id, c.result, c.detail) for c in analysis.context_checks])


def _insert_participations(connection: sqlite3.Connection, case_id: int, analysis: CaseAnalysis) -> None:
    """One at a time: a mention with candidates needs its row id for the rows beside it."""
    for p in analysis.participations:
        cursor = connection.execute(
            "INSERT INTO case_timeline_participations (case_id, entity_name, person_name, person_oab, relation, role, party_name, party_basis, matched_by,"
            " matched_text, evidence_strength, document_ref, movement_ref, page, effective_date, referenced_process, applies_to_case, context)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (case_id, p.entity_name, p.person_name, p.person_oab, p.relation, p.role, p.party_name, p.party_basis, p.matched_by, p.matched_text,
             p.evidence_strength, None if p.source_ref.startswith(MOVEMENT_PREFIX) else p.source_ref,
             p.source_ref if p.source_ref.startswith(MOVEMENT_PREFIX) else None, p.page, p.effective_date, p.referenced_process, int(p.applies_to_case), p.context))
        if p.candidates:
            insert_candidates(connection, cursor.lastrowid, case_id, p.candidates)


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


def list_events(connection: sqlite3.Connection, *, normalized_number: str = "", event_type: str = "", attribute: str = "",
                sei_document_id: str = "") -> list[dict[str, object]]:
    conditions, parameters = _conditions((("c.normalized_number", normalized_number), ("v.event_type", event_type), ("v.attribute", attribute),
                                          ("v.sei_document_id", sei_document_id)))
    rows = connection.execute("SELECT v.* FROM v_case_timeline_chronology v JOIN cases c ON c.formatted_number = v.case_number" + _where(conditions), parameters)
    return [dict(row) for row in rows]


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
