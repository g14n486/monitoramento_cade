"""Build ``consolidado.sqlite3`` from the processing base (the builder's and the AI filler's tables), by SQL only, and then
the screen tables the dashboard reads from it (``screen``).

The file is written beside the target and then renamed over it, so a dashboard reading it never sees a half-built base, and
the previous version is replaced whole (no migrations: everything here is derived). Given a snapshots folder, the previous version
is first copied there, named by when it was written, so the output of an older method can be compared with the new one.
"""

import os
import shutil
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from case_consolidation.case_grouping import BY_ANNEXATION, CaseGrouping
from case_consolidation.consolidated_schema import CONSOLIDATED_DDL
from case_consolidation.contract import check_contract
from case_consolidation.load_cases import load_cases, load_processes
from case_consolidation.load_audit_flags import load_audit_flags
from case_consolidation.load_conferences import load_conferences, mark_checked_evidence
from case_consolidation.load_evidence import load_evidence
from case_consolidation.load_executions import load_model_answers, load_rule_executions
from case_consolidation.load_fichas import load_fichas
from case_consolidation.load_participations import load_participations
from case_consolidation.load_parties import load_parties
from case_consolidation.load_relations import load_relations
from case_consolidation.load_timeline import load_events, load_movements
from case_consolidation.reference_tables import load_reference_tables
from case_consolidation.load_sector import load_sector
from case_consolidation.screen.tables import write_screen_tables


@dataclass(frozen=True, slots=True)
class ConsolidatedSummary:
    cases: int
    processes: int
    document_fichas: int
    evidence: int
    executions: int
    proposals: int
    readings: int
    audit_flags: int
    screen_report_entries: int


def write_consolidated(source: sqlite3.Connection, target: Path, grouping: CaseGrouping = BY_ANNEXATION, snapshots: Path | None = None) -> ConsolidatedSummary:
    check_contract(source)
    temporary = target.with_name(target.name + ".tmp")
    temporary.parent.mkdir(parents=True, exist_ok=True)
    temporary.unlink(missing_ok=True)
    _create_empty(temporary)
    source.commit()  # ATTACH cannot run inside a transaction
    source.execute("ATTACH DATABASE ? AS consolidado", (str(temporary),))
    try:
        counts = _load(source, grouping)
        source.commit()
    except BaseException:
        source.rollback()
        raise
    finally:
        source.execute("DETACH DATABASE consolidado")
    summary = ConsolidatedSummary(*counts, _write_screen(temporary))
    if snapshots is not None and target.exists():
        _keep_previous(target, snapshots)
    os.replace(temporary, target)
    return summary


def _keep_previous(target: Path, snapshots: Path) -> None:
    """Copied, not moved: the dashboard keeps reading the previous base until the new one takes its place."""
    written_at = datetime.fromtimestamp(target.stat().st_mtime, timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    snapshots.mkdir(parents=True, exist_ok=True)
    shutil.copy2(target, snapshots / f"{target.stem}_{written_at}{target.suffix}")


def _write_screen(path: Path) -> int:
    with closing(sqlite3.connect(path)) as consolidated:
        entries = write_screen_tables(consolidated).report_entries
        consolidated.commit()
    return entries


def _create_empty(path: Path) -> None:
    connection = sqlite3.connect(path)
    try:
        connection.executescript(CONSOLIDATED_DDL)
        connection.commit()
    finally:
        connection.close()


def _load(source: sqlite3.Connection, grouping: CaseGrouping) -> tuple[int, ...]:
    source.row_factory = sqlite3.Row
    executions = load_rule_executions(source)
    case_of_process = load_processes(source, grouping)
    fichas = load_fichas(source)
    load_reference_tables(source)
    load_movements(source)
    load_events(source)
    load_participations(source)
    load_parties(source)
    load_sector(source)
    load_relations(source)
    evidence = load_evidence(source)
    executions += load_model_answers(source, case_of_process)
    load_conferences(source)
    mark_checked_evidence(source)
    load_cases(source, grouping.rule)
    flags = load_audit_flags(source)
    return (_count(source, "caso"), _count(source, "processo"), fichas, evidence, executions, _count(source, "proposta_ia"),
            _count(source, "conferencia"), flags)


def _count(source: sqlite3.Connection, table: str) -> int:
    return source.execute(f"SELECT COUNT(*) FROM consolidado.{table}").fetchone()[0]
