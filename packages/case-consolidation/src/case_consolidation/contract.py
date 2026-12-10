"""What the consolidation requires of the processing base before it reads it: the tables' versions."""

import sqlite3

from run_toolkit.exceptions import CadeError

from case_consolidation.sources import table_exists

EXPECTED_TIMELINE_SCHEMA = "14"  # case_timeline_meta, owned by the builder
EXPECTED_AI_SCHEMA = "5"  # case_ai_meta, owned by the AI filler (optional: the base may have no proposals yet)


class ContractError(CadeError, ValueError):
    """The processing base is not in the shape the consolidation reads."""


def check_contract(source: sqlite3.Connection) -> None:
    _check_version(source, "case_timeline_meta", EXPECTED_TIMELINE_SCHEMA, "case-timeline-builder build", required=True)
    _check_version(source, "case_ai_meta", EXPECTED_AI_SCHEMA, "case-timeline-ai-filler plan", required=False)



def _check_version(source: sqlite3.Connection, table: str, expected: str, fix: str, *, required: bool) -> None:
    if not table_exists(source, table):
        if required:
            raise ContractError(f"A base não tem {table}: rode '{fix}' antes de consolidar.")
        return
    row = source.execute(f"SELECT value FROM {table} WHERE key = 'schema_version'").fetchone()
    found = row[0] if row else "desconhecida"
    if found != expected:
        raise ContractError(f"{table} está na versão {found}, esperado {expected}: rode '{fix}' para migrar a base.")
