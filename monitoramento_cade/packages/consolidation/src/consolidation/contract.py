"""What the consolidation requires of the processing base before it reads it: the tables' versions."""

import sqlite3

from run_toolkit.exceptions import ExpectedError

from consolidation.sources import table_exists

EXPECTED_TIMELINE_SCHEMA = "16"  # case_timeline_meta, owned by the builder
EXPECTED_AI_SCHEMA = "7"  # case_ai_meta, owned by ai-reading (optional: the base may have no proposals yet)
# 5 and 6 are read too: 5 lacks the reading tables and 6 their proof columns, and the build reads what exists (empty proofs at 6). A base
# refreshed by tools/atualizar_painel.sh never passes through ai-reading, so refusing them would stop the dashboard refresh for nothing.
ACCEPTED_AI_SCHEMAS = ("5", "6", "7")


class ContractError(ExpectedError, ValueError):
    """The processing base is not in the shape the consolidation reads."""


def check_contract(source: sqlite3.Connection) -> None:
    _check_version(source, "case_timeline_meta", EXPECTED_TIMELINE_SCHEMA, "timeline-builder build", required=True)
    _check_version(source, "case_ai_meta", ACCEPTED_AI_SCHEMAS, "ai-reading proposals", required=False)


def _check_version(source: sqlite3.Connection, table: str, expected: str | tuple[str, ...], fix: str, *, required: bool) -> None:
    if not table_exists(source, table):
        if required:
            raise ContractError(f"A base não tem {table}: rode '{fix}' antes de consolidar.")
        return
    row = source.execute(f"SELECT value FROM {table} WHERE key = 'schema_version'").fetchone()
    found = row[0] if row else "desconhecida"
    accepted = (expected,) if isinstance(expected, str) else expected
    if found not in accepted:
        raise ContractError(f"{table} está na versão {found}, esperado {' ou '.join(accepted)}: rode '{fix}' para migrar a base"
                            " (uma versão mais antiga que 16 no builder ou 5 na etapa de IA só migra com o commit 653ba80, cujos comandos eram case-timeline-builder build e case-timeline-ai-filler).")
