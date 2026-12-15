"""Which changes of a version came from the AI: those an accepted suggestion brought, with the evidence the suggestion cited.

A suggestion counts for the version in which it became ``aceita``, compared with the previous version's suggestions file;
everything else is a person's edit.
"""

from dataclasses import replace

from case_timeline_builder.dictionary_suggestions.suggestion import ACCEPTED, NEW_ENTITY, Suggestion
from case_timeline_builder.dictionary_suggestions.suggestion_file import read_suggestions
from case_timeline_builder.dictionary_versions.entity_changes import ENTITY_ADDED, TERM_ADDED, EntityChange
from case_timeline_builder.dictionary_versions.snapshot import DictionarySnapshot, materialized

FROM_THE_AI = "ia"


def with_origins(changes: list[EntityChange], before: DictionarySnapshot, after: DictionarySnapshot) -> list[EntityChange]:
    newly_accepted = _accepted(after).items() - _accepted(before).items()
    evidence = dict(newly_accepted)
    return [replace(change, origin=FROM_THE_AI, evidence=evidence[_key_of(change)]) if _key_of(change) in evidence else change for change in changes]


def _accepted(snapshot: DictionarySnapshot) -> dict[tuple[str, str, str], str]:
    with materialized(snapshot) as directory:
        return {s.key: s.evidence for s in read_suggestions(directory) if s.decision == ACCEPTED}


def _key_of(change: EntityChange) -> tuple[str, str, str] | None:
    if change.change == ENTITY_ADDED:
        return Suggestion(change.entity, change.kind, NEW_ENTITY, change.entity).key
    if change.change == TERM_ADDED:
        return Suggestion(change.entity, change.kind, change.term_kind, change.value).key
    return None
