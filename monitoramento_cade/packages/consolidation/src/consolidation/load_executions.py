"""``execucao``: what produced each value. One row per build of the rules (at a commit, with the hashes of rules and dictionaries) and one per
distinct way a model answered (exact model, effort, runner, prompt, builder logic)."""

import hashlib
import sqlite3

from consolidation.sources import table_exists

_RULE_BUILDS_SQL = """
INSERT INTO consolidado.execucao (id_execucao, metodo, git_commit, code_modified, logic_hash, dictionaries_hash, model_id, model_label, effort, runner_version,
                                  prompt_version, executed_at)
SELECT build_id, 'regra', git_commit, code_modified, logic_hash, dictionaries_hash, '', '', '', '', '', COALESCE(NULLIF(finished_at, ''), started_at)
FROM case_timeline_builds
"""
_PROPOSALS_SQL = """
SELECT a.*, c.formatted_number AS process, COALESCE(d.sei_document_id, '') AS document
FROM v_case_ai_proposals a
JOIN cases c ON c.case_id = a.case_id
LEFT JOIN case_timeline_documents d ON d.case_id = a.case_id AND d.source_ref = a.source_ref
ORDER BY a.imported_at
"""


def load_rule_executions(source: sqlite3.Connection) -> int:
    source.execute(_RULE_BUILDS_SQL)
    return source.execute("SELECT COUNT(*) FROM consolidado.execucao").fetchone()[0]


def load_model_answers(source: sqlite3.Connection, case_of_process: dict[str, str]) -> int:
    """Each stored answer becomes a ``proposta_ia`` row pointing at the execution that produced it; returns the number of executions added."""
    if not table_exists(source, "case_ai_proposals"):
        return 0
    executions: dict[str, tuple] = {}
    answers = []
    for row in source.execute(_PROPOSALS_SQL).fetchall():
        execution_id, execution = _execution_of(row)
        executions.setdefault(execution_id, execution)
        answers.append((case_of_process.get(row["process"], ""), row["process"], row["document"], row["variable"], row["source_ref"], row["pack_id"], row["status"],
                        row["answer_json"] or "", row["quote"], row["quote_page"], row["reason"], execution_id, row["promoted_by"], row["promoted_at"],
                        int(row["stale"]), row["contexto"] if "contexto" in row.keys() else ""))  # a base at AI schema 6 has no contexto yet
    source.executemany("INSERT INTO consolidado.execucao (id_execucao, metodo, git_commit, code_modified, logic_hash, dictionaries_hash, model_id, model_label, effort,"
                       " runner_version, prompt_version, executed_at) VALUES (?, ?, ?, ?, ?, '', ?, ?, ?, ?, ?, ?)", [(i, *e) for i, e in executions.items()])
    source.executemany("INSERT INTO consolidado.proposta_ia VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", answers)
    return len(executions)


def _execution_of(row: sqlite3.Row) -> tuple[str, tuple]:
    """Answers made the same way share an execution. Without a model id (a person, or an answer from before it was recorded) the method is undefined."""
    method = "llm" if row["model_id"] else "indefinido"
    key = "|".join((method, row["model_id"] or row["model"], row["effort"], row["runner_version"], row["git_commit"], str(row["code_modified"]), row["prompt_version"],
                    row["builder_logic_hash"]))
    execution_id = f"{method}-{hashlib.sha256(key.encode('utf-8')).hexdigest()[:12]}"
    return execution_id, (method, row["git_commit"], row["code_modified"], row["builder_logic_hash"], row["model_id"], row["model"], row["effort"], row["runner_version"],
                          row["prompt_version"], row["imported_at"])
