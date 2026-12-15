"""Orchestration: read collected cases, build their rows, store them. The only module that mixes pure stages with I/O."""

import sqlite3
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from uuid import uuid4

from cade_case_store.case_repository import CaseRepository
from case_timeline_builder.analysis.case_analysis import CaseAnalysis, analyze_case
from case_timeline_builder.analysis.case_summary import summarize_case
from case_timeline_builder.domain.dictionaries import Dictionaries
from case_timeline_builder.domain.timeline_entry import FILLED, TO_FILL
from case_timeline_builder.extraction.document_text import OK
from case_timeline_builder.extraction.case_documents import text_reader
from case_timeline_builder.extraction.text_store import TextStore
from case_timeline_builder.storage.entry_storage import finish_build, start_build
from case_timeline_builder.storage.reference_storage import write_reference_tables
from case_timeline_builder.storage.extraction_storage import replace_case_results, write_entities
from case_timeline_builder.logic_fingerprint import logic_fingerprint
from run_toolkit.code_version import current_code_version
from case_timeline_builder.storage.timeline_tables import ensure_timeline_tables
from case_timeline_builder.storage.case_inputs import record_case_input, stored_case_inputs
from case_timeline_builder.build_inputs import build_context, case_input_hash, is_unchanged, valid_until
from case_timeline_builder.triggers import ALL_TRIGGERS
from case_timeline_builder.domain.version import LOGIC_VERSION


_TOTALS = ("filled", "to_fill", "unrecognized", "observations", "unattributed", "participations", "events", "without_text")


@dataclass(frozen=True, slots=True)
class BuildSummary:
    build_id: str
    logic_hash: str
    cases_built: int
    cases_skipped: int  # not collected yet
    cases_unchanged: int  # same inputs as their last build: rows kept
    totals: dict[str, int]  # over the cases built now

    def to_dict(self) -> dict[str, object]:
        t = self.totals
        return {
            "build_id": self.build_id, "logic_hash": self.logic_hash, "cases_built": self.cases_built, "cases_skipped": self.cases_skipped,
            "cases_unchanged": self.cases_unchanged, "filled_rows": t["filled"], "rows_to_fill": t["to_fill"], "unrecognized_records": t["unrecognized"],
            "observations": t["observations"], "unattributed_observations": t["unattributed"], "participations": t["participations"],
            "events": t["events"], "documents_without_text": t["without_text"],
        }


def build_case_timelines(connection: sqlite3.Connection, dictionaries: Dictionaries, files_root: Path, text_store: TextStore,
                         normalized_number: str = "", *, full: bool = False, as_of: str = "") -> BuildSummary:
    """Rebuild the derived rows of every collected case (or one) whose inputs changed, or all with ``full``. Recorded values are left alone.

    ``files_root`` is where the collector's ``current_file_path`` is relative to; ``text_store`` keeps extracted texts;
    ``as_of`` (default: today) is the day the summary states the case on.
    """
    ensure_timeline_tables(connection)
    logic_hash = logic_fingerprint(ALL_TRIGGERS)
    build_id = uuid4().hex
    code = current_code_version()
    write_entities(connection, dictionaries)
    write_reference_tables(connection, dictionaries)
    start_build(connection, build_id, logic_hash, LOGIC_VERSION, dictionaries.fingerprint, code)
    cases = CaseRepository(connection).query_cases(**({"normalized_number": normalized_number} if normalized_number else {}))
    collected = [case for case in cases if case.is_case_page_collected]
    context = build_context(logic_hash, dictionaries.fingerprint, code)
    stored = {} if full else stored_case_inputs(connection)
    read_text = text_reader(files_root, text_store)
    as_of = as_of or date.today().isoformat()

    totals, built = dict.fromkeys(_TOTALS, 0), 0
    for case in collected:
        input_hash = case_input_hash(case, context)
        if is_unchanged(input_hash, stored.get(case.case_id), as_of):
            continue
        analysis = analyze_case(case, dictionaries, read_text)
        replace_case_results(connection, build_id, case.case_id, analysis, summarize_case(case, analysis, as_of))
        record_case_input(connection, case.case_id, build_id, input_hash, valid_until([e.as_row() for e in analysis.events], as_of))
        _add_totals(totals, analysis)
        built += 1
    unchanged = len(collected) - built
    finish_build(connection, build_id, built, len(cases) - built)
    return BuildSummary(build_id, logic_hash, built, len(cases) - len(collected), unchanged, totals)


def _add_totals(totals: dict[str, int], analysis: CaseAnalysis) -> None:
    totals["filled"] += sum(e.status == FILLED for e in analysis.entries)
    totals["to_fill"] += sum(e.status == TO_FILL for e in analysis.entries)
    totals["unrecognized"] += len(analysis.unrecognized_records)
    totals["observations"] += len(analysis.observations)
    totals["unattributed"] += sum(not o.subject for o in analysis.observations)
    totals["participations"] += len(analysis.participations)
    totals["events"] += len(analysis.events)
    totals["without_text"] += sum(d.text is not None and d.text.status != OK for d in analysis.documents)
