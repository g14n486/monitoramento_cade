"""Which suggestions are new: never made before (whatever was decided), not already in the dictionary, and not a term a person removed."""

from collections.abc import Iterable

from text_tools.text_matching import normalize_for_matching
from case_timeline_builder.dictionary_suggestions.suggestion import NEW_ENTITY, Suggestion
from case_timeline_builder.domain.dictionaries import Dictionaries


def new_suggestions(candidates: Iterable[Suggestion], already_made: Iterable[Suggestion], dictionaries: Dictionaries,
                    removed_terms: set[tuple[str, str, str]]) -> list[Suggestion]:
    """``removed_terms`` holds (entity, term kind or ``entidade``, value) of every removal in the dictionary's history."""
    seen = {s.key for s in already_made} | {_key(entity, field, value) for entity, field, value in removed_terms}
    present = _present_keys(dictionaries)
    fresh = []
    for candidate in candidates:
        if candidate.key in seen or candidate.key in present or (candidate.field == NEW_ENTITY and dictionaries.entity_called(candidate.value)):
            continue
        seen.add(candidate.key)
        fresh.append(candidate)
    return fresh


def _present_keys(dictionaries: Dictionaries) -> set[tuple[str, str, str]]:
    keys = {_key(entity.name, NEW_ENTITY, entity.name) for entity in dictionaries.entities}
    for entity in dictionaries.entities:
        keys |= {_key(entity.name, field, value) for field, values in entity.terms().items() for value in values}
        keys |= {_key(entity.name, "apelido", entity.name)}  # the name itself needs no alias
    return keys


def _key(entity: str, field: str, value: str) -> tuple[str, str, str]:
    return (normalize_for_matching(entity), field, normalize_for_matching(value))
