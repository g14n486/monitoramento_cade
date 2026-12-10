"""Saving the checked answers, listing them, and promoting a confirmed one into the builder's recorded values."""

import json
import sqlite3
from datetime import datetime, timezone

from cade_case_store.database import database_transaction
from case_timeline_ai_filler.answer_schemas import CITATION_VARIABLE
from case_timeline_ai_filler.answer_validation import NAMES_OUTSIDE_PARTIES, VALID, Verdict
from case_timeline_builder.storage.entry_storage import record_value

PROMOTED = "promovida"

_LIST_SQL = """
SELECT c.formatted_number AS case_number, a.variable, a.source_ref, a.pack_id, a.status, a.answer_json, a.quote, a.quote_page, a.reason,
       a.model, a.prompt_version, a.imported_at, a.promoted_by, a.promoted_at,
       CASE WHEN a.source_ref LIKE 'citation:%'  -- a dossier has no single file: it is stale when the builder's logic changed since it was made
            THEN a.builder_logic_hash <> COALESCE((SELECT logic_hash FROM case_timeline_builds ORDER BY started_at DESC LIMIT 1), '')
            ELSE COALESCE(a.document_sha256 <> p.current_file_sha256, 1) END AS stale
FROM case_ai_proposals a
JOIN cases c USING (case_id)
LEFT JOIN case_protocols p ON p.case_id = a.case_id AND a.source_ref = 'protocol:' || p.protocol_number
"""


def save_verdict(connection: sqlite3.Connection, pack: dict[str, object], verdict: Verdict, model: str) -> None:
    """Store (or replace) the verdict for this pack; a promoted proposal is never overwritten."""
    case_id = _case_id(connection, str(pack["case"]["number"]))  # type: ignore[index]
    document = pack["document"]
    with database_transaction(connection):
        connection.execute(
            "INSERT INTO case_ai_proposals (case_id, variable, source_ref, pack_id, status, answer_json, quote, quote_page, reason, model, prompt_version,"
            " document_sha256, builder_logic_hash, imported_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)"
            " ON CONFLICT (case_id, variable, source_ref, pack_id) DO UPDATE SET status = excluded.status, answer_json = excluded.answer_json,"
            " quote = excluded.quote, quote_page = excluded.quote_page, reason = excluded.reason, model = excluded.model, imported_at = excluded.imported_at"
            " WHERE case_ai_proposals.status <> 'promovida'",
            (case_id, pack["variable"], document["source_ref"], pack["pack_id"], verdict.status,  # type: ignore[index]
             json.dumps(verdict.answer, ensure_ascii=False, sort_keys=True) if verdict.answer else None, verdict.quote, verdict.page, verdict.reason,
             model, pack["prompt_version"], document["sha256"], pack["builder_logic_hash"], _now()))  # type: ignore[index]


def list_proposals(connection: sqlite3.Connection, *, normalized_number: str = "", status: str = "", variable: str = "") -> list[dict[str, object]]:
    conditions, parameters = [], []
    for column, wanted in (("c.normalized_number", normalized_number), ("a.status", status), ("a.variable", variable)):
        if wanted:
            conditions.append(f"{column} = ?")
            parameters.append(wanted)
    rows = connection.execute(_LIST_SQL + (" WHERE " + " AND ".join(conditions) if conditions else "") + " ORDER BY c.normalized_number, a.variable, a.source_ref",
                              parameters)
    return [{**dict(row), "answer": json.loads(row["answer_json"]) if row["answer_json"] else None, "stale": bool(row["stale"])} for row in rows]


def promote(connection: sqlite3.Connection, normalized_number: str, pack_id: str, reviewer: str) -> dict[str, object]:
    """Record a valid, non-stale proposal as the builder's value for that document; who and what produced it stays in ``recorded_by``."""
    if not reviewer.strip():
        raise ValueError("Informe quem confirmou a proposta (--reviewer).")
    found = [p for p in list_proposals(connection, normalized_number=normalized_number) if p["pack_id"] == pack_id]
    if not found:
        raise ValueError(f"Não há proposta {pack_id} no processo.")
    proposal = found[0]
    if proposal["status"] not in (VALID, NAMES_OUTSIDE_PARTIES):
        raise ValueError(f"Só propostas válidas ou com nomes a conferir são promovidas; esta está '{proposal['status']}'.")
    if proposal["stale"]:
        raise ValueError("O documento mudou desde que o pacote foi feito; gere o pacote de novo.")
    recorded_by = f"{proposal['model']} (pacote {proposal['prompt_version']}); confirmado por {reviewer.strip()}"
    # Two transactions: if the status update fails, promoting again rewrites the same value, which is harmless.
    # A citation assessment is no timeline variable: confirming it only marks the proposal (v_case_ai_citation_assessments shows it).
    if proposal["variable"] != CITATION_VARIABLE:
        record_value(connection, normalized_number, str(proposal["variable"]), str(proposal["source_ref"]), proposal["answer"],  # type: ignore[arg-type]
                     recorded_by)
    with database_transaction(connection):
        connection.execute("UPDATE case_ai_proposals SET status = ?, promoted_by = ?, promoted_at = ? WHERE case_id = ? AND variable = ? AND source_ref = ?"
                           " AND pack_id = ?", (PROMOTED, reviewer.strip(), _now(), _case_id(connection, str(proposal["case_number"])), proposal["variable"],
                                                proposal["source_ref"], pack_id))
    return proposal


def _case_id(connection: sqlite3.Connection, case_number: str) -> int:
    row = connection.execute("SELECT case_id FROM cases WHERE formatted_number = ?", (case_number,)).fetchone()
    if row is None:
        raise ValueError(f"Processo {case_number} não está na base.")
    return row[0]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
