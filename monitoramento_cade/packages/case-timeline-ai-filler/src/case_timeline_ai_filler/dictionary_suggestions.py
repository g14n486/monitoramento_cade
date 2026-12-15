"""Turning confirmed answers of the dictionary question into suggestions a person decides on, in ``dict/sugestoes.csv``.

Only valid (or promoted) answers that are not stale; a term already suggested, already in the dictionary or removed by a
person in a versioned change is left out, so running this again adds nothing new.
"""

import sqlite3
from pathlib import Path

from case_timeline_ai_filler.cloze.item_packs import ITEM_SEPARATOR
from case_timeline_ai_filler.cloze.item_variables import DICTIONARY_TERM_VARIABLE
from case_timeline_ai_filler.storage.proposal_storage import list_proposals
from case_timeline_builder.dictionary_suggestions.memory import new_suggestions
from case_timeline_builder.dictionary_suggestions.suggestion import Suggestion
from case_timeline_builder.dictionary_suggestions.suggestion_file import append_suggestions, read_suggestions
from case_timeline_builder.dictionary_versions.version_store import removed_terms
from case_timeline_builder.domain.dictionaries import Dictionaries

MAX_EXCERPT_CHARS = 300
_CONFIRMED = ("valida", "promovida")


def suggest_terms(connection: sqlite3.Connection, dict_dir: Path, dictionaries: Dictionaries) -> dict[str, int]:
    answers = [p for p in list_proposals(connection, variable=DICTIONARY_TERM_VARIABLE) if p["status"] in _CONFIRMED and not p["stale"]]
    candidates = [_suggestion_of(answer) for answer in answers]
    fresh = new_suggestions(candidates, read_suggestions(dict_dir), dictionaries, removed_terms(connection))
    if fresh:
        append_suggestions(dict_dir, fresh)
    return {"respostas_confirmadas": len(answers), "novas": len(fresh)}


def _suggestion_of(answer: dict[str, object]) -> Suggestion:
    row = answer["answer"]
    document_ref = str(answer["source_ref"]).split(ITEM_SEPARATOR, 1)[0]
    return Suggestion(entity=row["entidade"], entity_kind=row["tipo_entidade"], field=row["campo"], value=row["valor"],  # type: ignore[index]
                      case_number=str(answer["case_number"]), document=document_ref.removeprefix("protocol:"), page=int(answer["quote_page"] or 0),
                      excerpt=str(answer["quote"] or "")[:MAX_EXCERPT_CHARS], origin=f"{answer['model']} ({DICTIONARY_TERM_VARIABLE} v{answer['prompt_version']})")
