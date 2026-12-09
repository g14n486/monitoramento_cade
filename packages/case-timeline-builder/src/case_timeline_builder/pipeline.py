"""Orchestration: read collected cases, build their rows, store them. The only module that mixes pure stages with I/O."""

import sqlite3
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from cade_core.case_repository import CaseRepository
from cade_core.models import StoredProtocol
from .case_analysis import analyze_case
from cade_core.dictionaries import Dictionaries
from .document_text import DocumentText, read_document_text
from .entry_storage import finish_build, start_build
from .extraction_storage import replace_case_results, write_entities
from .logic_fingerprint import logic_fingerprint
from .timeline_tables import ensure_timeline_tables
from .triggers import ALL_TRIGGERS
from .version import LOGIC_VERSION


@dataclass(frozen=True, slots=True)
class BuildSummary:
    build_id: str
    logic_hash: str
    cases_built: int
    cases_skipped: int
    filled_rows: int
    rows_to_fill: int
    unrecognized_records: int
    observations: int
    unattributed_observations: int
    participations: int
    documents_without_text: int

    def to_dict(self) -> dict[str, object]:
        return {
            "build_id": self.build_id, "logic_hash": self.logic_hash, "cases_built": self.cases_built, "cases_skipped": self.cases_skipped,
            "filled_rows": self.filled_rows, "rows_to_fill": self.rows_to_fill, "unrecognized_records": self.unrecognized_records,
            "observations": self.observations, "unattributed_observations": self.unattributed_observations,
            "participations": self.participations, "documents_without_text": self.documents_without_text,
        }


def build_case_timelines(connection: sqlite3.Connection, dictionaries: Dictionaries, files_root: Path, text_cache: Path,
                         normalized_number: str = "") -> BuildSummary:
    """Rebuild the derived rows of every collected case (or one). Recorded values are left alone.

    ``files_root`` is where the collector's ``current_file_path`` is relative to; ``text_cache`` holds extracted texts.
    """
    ensure_timeline_tables(connection)
    logic_hash = logic_fingerprint(ALL_TRIGGERS)
    build_id = uuid4().hex
    write_entities(connection, dictionaries)
    start_build(connection, build_id, logic_hash, LOGIC_VERSION, dictionaries.fingerprint)
    cases = CaseRepository(connection).query_cases(**({"normalized_number": normalized_number} if normalized_number else {}))
    collected = [case for case in cases if case.is_case_page_collected]

    def read_text(protocol: StoredProtocol) -> DocumentText:
        return read_document_text(files_root / protocol.current_file_path, protocol.current_file_format, protocol.current_file_sha256, text_cache)

    totals = dict.fromkeys(("filled", "to_fill", "unrecognized", "observations", "unattributed", "participations", "without_text"), 0)
    for case in collected:
        analysis = analyze_case(case, dictionaries, read_text)
        replace_case_results(connection, build_id, case.case_id, analysis)
        totals["filled"] += sum(e.status == "filled" for e in analysis.entries)
        totals["to_fill"] += sum(e.status == "to_fill" for e in analysis.entries)
        totals["unrecognized"] += len(analysis.unrecognized_records)
        totals["observations"] += len(analysis.observations)
        totals["unattributed"] += sum(not o.subject for o in analysis.observations)
        totals["participations"] += len(analysis.participations)
        totals["without_text"] += sum(d.text is not None and d.text.status != "ok" for d in analysis.documents)
    finish_build(connection, build_id, len(collected), len(cases) - len(collected))
    return BuildSummary(build_id, logic_hash, len(collected), len(cases) - len(collected), totals["filled"], totals["to_fill"], totals["unrecognized"],
                        totals["observations"], totals["unattributed"], totals["participations"], totals["without_text"])
