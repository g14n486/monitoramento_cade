"""Saving the checked answers, listing them, and promoting a confirmed one into the builder's recorded values."""

import json
import sqlite3
from datetime import datetime, timezone

from cade_case_store.database import database_transaction
from case_timeline_ai_filler.answers.answer_schemas import VARIABLES_WITHOUT_TIMELINE_VALUE
from case_timeline_ai_filler.answers.answer_validation import NAMES_OUTSIDE_PARTIES, VALID, Verdict
from case_timeline_ai_filler.answers.producer import Producer
from case_timeline_ai_filler.storage.proposal_tables import PRODUCER_KEY_COLUMNS
from case_timeline_builder.storage.entry_storage import record_value

PROMOTED = "promovida"

_LIST_SQL = """
SELECT c.formatted_number AS case_number, a.variable, a.source_ref, a.pack_id, a.status, a.answer_json, a.quote, a.quote_page, a.reason,
       a.model, a.model_id, a.effort, a.runner_version, a.git_commit, a.code_modified, a.prompt_version, a.imported_at, a.promoted_by, a.promoted_at, a.stale
FROM v_case_ai_proposals a
JOIN cases c USING (case_id)
"""


def save_verdict(connection: sqlite3.Connection, pack: dict[str, object], verdict: Verdict, producer: Producer) -> None:
    """Store (or replace) this producer's verdict for this pack; another producer's answer is kept beside it, and a promoted one is never overwritten."""
    case_id = _case_id(connection, str(pack["case"]["number"]))  # type: ignore[index]
    document = pack["document"]
    with database_transaction(connection):
        connection.execute(
            "INSERT INTO case_ai_proposals (case_id, variable, source_ref, pack_id, status, answer_json, quote, quote_page, reason, model, model_id, effort,"
            " runner_version, git_commit, code_modified, prompt_version, document_sha256, builder_logic_hash, imported_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)"
            f" ON CONFLICT (case_id, variable, source_ref, pack_id, {', '.join(PRODUCER_KEY_COLUMNS)}) DO UPDATE SET status = excluded.status,"
            " answer_json = excluded.answer_json, quote = excluded.quote, quote_page = excluded.quote_page, reason = excluded.reason,"
            " model_id = excluded.model_id, imported_at = excluded.imported_at"
            " WHERE case_ai_proposals.status <> 'promovida'",
            (case_id, pack["variable"], document["source_ref"], pack["pack_id"], verdict.status,  # type: ignore[index]
             json.dumps(verdict.answer, ensure_ascii=False, sort_keys=True) if verdict.answer else None, verdict.quote, verdict.page, verdict.reason,
             producer.label, producer.model_id, producer.effort, producer.runner_version, producer.git_commit, int(producer.code_modified), pack["prompt_version"], document["sha256"], pack["builder_logic_hash"], _now()))  # type: ignore[index]


def list_proposals(connection: sqlite3.Connection, *, normalized_number: str = "", status: str = "", variable: str = "") -> list[dict[str, object]]:
    conditions, parameters = [], []
    for column, wanted in (("c.normalized_number", normalized_number), ("a.status", status), ("a.variable", variable)):
        if wanted:
            conditions.append(f"{column} = ?")
            parameters.append(wanted)
    rows = connection.execute(_LIST_SQL + (" WHERE " + " AND ".join(conditions) if conditions else "") + " ORDER BY c.normalized_number, a.variable, a.source_ref",
                              parameters)
    return [{**dict(row), "answer": json.loads(row["answer_json"]) if row["answer_json"] else None, "stale": bool(row["stale"])} for row in rows]


def promote(connection: sqlite3.Connection, normalized_number: str, pack_id: str, reviewer: str, model: str = "") -> dict[str, object]:
    """Record a valid, non-stale proposal as the builder's value for that document; who and what produced it stays in ``recorded_by``.

    When several models answered the pack, ``model`` says whose answer is confirmed; of that model's answers, the latest imported one.
    Only one answer per pack is ever confirmed: it is the one written into the builder's value.
    """
    if not reviewer.strip():
        raise ValueError("Informe quem confirmou a proposta (--reviewer).")
    proposal = _proposal_to_promote(connection, normalized_number, pack_id, model)
    if proposal["status"] not in (VALID, NAMES_OUTSIDE_PARTIES):
        raise ValueError(f"Só propostas válidas ou com nomes a conferir são promovidas; esta está '{proposal['status']}'.")
    if proposal["stale"]:
        raise ValueError("O documento mudou desde que o pacote foi feito; gere o pacote de novo.")
    recorded_by = f"{proposal['model']} (pacote {proposal['prompt_version']}); confirmado por {reviewer.strip()}"
    # Two transactions: if the status update fails, promoting again rewrites the same value, which is harmless.
    # A citation assessment or a check is no timeline variable: confirming it only marks the proposal.
    if proposal["variable"] not in VARIABLES_WITHOUT_TIMELINE_VALUE:
        record_value(connection, normalized_number, str(proposal["variable"]), str(proposal["source_ref"]), proposal["answer"],  # type: ignore[arg-type]
                     recorded_by)
    with database_transaction(connection):
        connection.execute("UPDATE case_ai_proposals SET status = ?, promoted_by = ?, promoted_at = ? WHERE case_id = ? AND variable = ? AND source_ref = ?"
                           f" AND pack_id = ? AND {' AND '.join(f'{c} = ?' for c in PRODUCER_KEY_COLUMNS)}",
                           (PROMOTED, reviewer.strip(), _now(), _case_id(connection, str(proposal["case_number"])), proposal["variable"], proposal["source_ref"],
                            pack_id, *(proposal[c] for c in PRODUCER_KEY_COLUMNS)))
    return proposal


def _proposal_to_promote(connection: sqlite3.Connection, normalized_number: str, pack_id: str, model: str) -> dict[str, object]:
    found = [p for p in list_proposals(connection, normalized_number=normalized_number) if p["pack_id"] == pack_id]
    if not found:
        raise ValueError(f"Não há proposta {pack_id} no processo.")
    promoted = sorted(str(p["model"]) for p in found if p["status"] == PROMOTED)
    if promoted:
        raise ValueError(f"Há resposta já confirmada para o pacote {pack_id} ({', '.join(promoted)}); só uma resposta vale como valor do processo.")
    if model:
        found = [p for p in found if p["model"] == model]
        if not found:
            raise ValueError(f"Não há resposta de {model} ao pacote {pack_id}.")
    models = sorted({str(p["model"]) for p in found})
    if len(models) > 1:
        raise ValueError(f"O pacote {pack_id} tem respostas de {', '.join(models)}; diga qual confirmar (--model).")
    return max(found, key=lambda p: str(p["imported_at"]))


def _case_id(connection: sqlite3.Connection, case_number: str) -> int:
    row = connection.execute("SELECT case_id FROM cases WHERE formatted_number = ?", (case_number,)).fetchone()
    if row is None:
        raise ValueError(f"Processo {case_number} não está na base.")
    return row[0]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
