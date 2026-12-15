"""Applying the decisions written in ``dict/sugestoes.csv``: accepted terms and entities enter their CSV, all of them or none.

The changed dictionary is checked by the same loader a build uses before any file is written; a mistake (a person with
one name, an alias of another entity) refuses the whole batch with the reason, and nothing changes. Then the decisions are
recorded (``aceita``, ``rejeitada``). Versioning stays a separate command: applying is reviewing, versioning is publishing.
"""

import tempfile
from dataclasses import replace
from pathlib import Path

from run_toolkit.atomic_files import write_file_atomically
from run_toolkit.exceptions import CadeError
from case_timeline_builder.dictionary_suggestions.entity_csv import add_entity, add_term
from case_timeline_builder.dictionary_suggestions.suggestion import (ACCEPT, ACCEPTED, COLUMN_OF_FIELD, NEW_ENTITY, PENDING, REJECT, REJECTED,
                                                                     Suggestion)
from case_timeline_builder.dictionary_suggestions.suggestion_file import SUGGESTIONS_FILE, read_suggestions, write_suggestions
from case_timeline_builder.domain.dictionaries import KIND_BY_FILE, load_dictionaries
from case_timeline_builder.domain.editable_tables import EditableTableError

FILE_OF_KIND = {kind: file_name for file_name, kind in KIND_BY_FILE.items()}


class SuggestionError(CadeError):
    """The decisions cannot be applied as written; the message says which and why."""


def apply_decisions(dict_dir: Path) -> dict[str, int]:
    try:
        suggestions = read_suggestions(dict_dir)
    except EditableTableError as exc:
        raise SuggestionError(str(exc)) from exc
    if not suggestions:
        return {"aplicadas": 0, "rejeitadas": 0, "pendentes": 0}
    accepted = [s for s in suggestions if s.decision == ACCEPT]
    changed = _changed_files(dict_dir, accepted)
    _require_valid(dict_dir, changed)
    for name, text in changed.items():
        write_file_atomically(dict_dir / name, text.encode("utf-8"))
    write_suggestions(dict_dir, [_recorded(s) for s in suggestions])
    return {"aplicadas": len(accepted), "rejeitadas": sum(s.decision == REJECT for s in suggestions),
            "pendentes": sum(s.decision == PENDING for s in suggestions)}


def _changed_files(dict_dir: Path, accepted: list[Suggestion]) -> dict[str, str]:
    texts: dict[str, str] = {}
    for suggestion in sorted(accepted, key=lambda s: s.field != NEW_ENTITY):  # new entities first: a term may belong to one of them
        name = FILE_OF_KIND[suggestion.entity_kind]
        if name not in texts:
            path = dict_dir / name
            texts[name] = path.read_bytes().decode("utf-8") if path.exists() else ""
        try:
            texts[name] = (add_entity(texts[name], suggestion.value) if suggestion.field == NEW_ENTITY
                           else add_term(texts[name], suggestion.entity, COLUMN_OF_FIELD[suggestion.field], suggestion.value))
        except KeyError as exc:
            raise SuggestionError(f"{SUGGESTIONS_FILE}, sugestão {suggestion.suggestion_id}: {exc.args[0]}") from exc
    return texts


def _require_valid(dict_dir: Path, changed: dict[str, str]) -> None:
    """The dictionary as it would be, read by the build's loader in a copy of the folder."""
    with tempfile.TemporaryDirectory(prefix="dicionario-") as directory:
        trial = Path(directory)
        for path in dict_dir.glob("*.csv"):
            (trial / path.name).write_bytes(path.read_bytes())
        for name, text in changed.items():
            (trial / name).write_bytes(text.encode("utf-8"))
        try:
            load_dictionaries(trial)
        except EditableTableError as exc:
            raise SuggestionError(f"As sugestões aceitas deixariam o dicionário inválido, nada foi aplicado: {exc}") from exc


def _recorded(suggestion: Suggestion) -> Suggestion:
    done = {ACCEPT: ACCEPTED, REJECT: REJECTED}.get(suggestion.decision)
    if done is None:
        return suggestion
    return replace(suggestion, decision=done)
