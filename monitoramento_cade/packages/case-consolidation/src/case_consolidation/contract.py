"""What the consolidation requires of the processing base before it reads it: the tables' versions."""

import sqlite3

from run_toolkit.exceptions import CadeError

from case_consolidation.sources import table_exists

EXPECTED_TIMELINE_SCHEMA = "16"  # case_timeline_meta, owned by the builder
EXPECTED_AI_SCHEMA = "6"  # case_ai_meta, owned by the AI filler (optional: the base may have no proposals yet)
# 5 is read too: the difference is only the reading tables, which the build loads when they exist. A base refreshed by tools/atualizar_painel.sh
# never passes through the filler, so refusing 5 would stop the dashboard refresh for nothing.
ACCEPTED_AI_SCHEMAS = ("5", "6")


class ContractError(CadeError, ValueError):
    """The processing base is not in the shape the consolidation reads."""


def check_contract(source: sqlite3.Connection) -> None:
    _check_version(source, "case_timeline_meta", EXPECTED_TIMELINE_SCHEMA, "case-timeline-builder build", required=True)
    _check_version(source, "case_ai_meta", ACCEPTED_AI_SCHEMAS, "case-timeline-ai-filler proposals", required=False)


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
                            " (uma versão mais antiga que 16 no builder ou 5 no filler só migra com o commit 653ba80).")
