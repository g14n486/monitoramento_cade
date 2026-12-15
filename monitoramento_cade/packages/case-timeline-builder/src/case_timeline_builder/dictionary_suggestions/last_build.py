"""What the current dictionary finds in a case, read from the last build when that build is still current for the case."""

import sqlite3
from collections.abc import Callable
from datetime import date

from cade_case_store.models import StoredCase
from run_toolkit.code_version import current_code_version
from text_tools.text_matching import normalize_for_matching
from case_timeline_builder.build_inputs import build_context, case_input_hash, is_unchanged
from case_timeline_builder.dictionary_suggestions.impact import Place
from case_timeline_builder.domain.dictionaries import Dictionaries
from case_timeline_builder.logic_fingerprint import logic_fingerprint
from case_timeline_builder.storage.case_inputs import stored_case_inputs
from case_timeline_builder.triggers import ALL_TRIGGERS

_PLACES_SQL = """
SELECT coalesce(entity_name, ''), coalesce(document_ref, movement_ref), page FROM case_timeline_participations WHERE case_id = ?
"""


def found_by_last_build(connection: sqlite3.Connection, dictionaries: Dictionaries,
                        otherwise: Callable[[StoredCase], set[Place]]) -> tuple[Callable[[StoredCase], set[Place]], list[int]]:
    """The places a case's current build found, and the ids of the cases read that way (the rest go to ``otherwise``)."""
    context = build_context(logic_fingerprint(ALL_TRIGGERS), dictionaries.fingerprint, current_code_version())
    stored = stored_case_inputs(connection) if _has_marks(connection) else {}
    today = date.today().isoformat()
    reused: list[int] = []

    def places(case: StoredCase) -> set[Place]:
        if not is_unchanged(case_input_hash(case, context), stored.get(case.case_id), today):
            return otherwise(case)
        reused.append(case.case_id)
        return {(normalize_for_matching(entity), ref, page) for entity, ref, page in connection.execute(_PLACES_SQL, (case.case_id,))}
    return places, reused


def _has_marks(connection: sqlite3.Connection) -> bool:
    return connection.execute("SELECT 1 FROM sqlite_master WHERE name = 'case_timeline_case_inputs'").fetchone() is not None
