"""What a suggestion would change, measured by the build's own analysis: participations it would create and in how many cases.

Each case is analysed twice, as a build would and writing nothing: with the current dictionary and with every suggestion
added. Only what the current one does not find counts, at the level of entity, document and page: a longer alias wins
over a shorter one on the same words ("LCA Consultoria" over "LCA"), and such a mention was already found. Each new
participation is credited to the suggestion whose term it matched. The texts come through the build's reader and cache;
the cost is that of two builds without writing.
"""

from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace

from text_tools.text_matching import normalize_for_matching
from cade_case_store.models import StoredCase
from case_timeline_builder.analysis.case_analysis import analyze_case
from case_timeline_builder.dictionary_suggestions.suggestion import NEW_ENTITY, Suggestion
from case_timeline_builder.domain.dictionaries import Dictionaries, Entity
from case_timeline_builder.extraction.case_documents import TextReader

MAX_EXAMPLES = 3
_ENTITY_FIELD = {"apelido": "aliases", "dominio": "domains", "pessoa": "people"}


@dataclass(frozen=True, slots=True)
class Impact:
    participations: int
    cases: int
    examples: str


def with_suggestions(dictionaries: Dictionaries, suggestions: Iterable[Suggestion]) -> Dictionaries:
    entities = {normalize_for_matching(e.name): e for e in dictionaries.entities}
    ordered = sorted(suggestions, key=lambda s: s.field != NEW_ENTITY)
    for s in ordered:
        if s.field == NEW_ENTITY:
            entities.setdefault(normalize_for_matching(s.value), Entity(s.value, s.entity_kind))
            continue
        key = normalize_for_matching(s.entity)
        if key in entities:
            attribute = _ENTITY_FIELD[s.field]
            entities[key] = replace(entities[key], **{attribute: (*getattr(entities[key], attribute), s.value)})
    return replace(dictionaries, entities=tuple(entities.values()))


def suggestion_impacts(cases: Iterable[StoredCase], dictionaries: Dictionaries, read_text: TextReader,
                       suggestions: list[Suggestion], analyze: Callable = analyze_case) -> dict[str, Impact]:
    trial = with_suggestions(dictionaries, suggestions)
    credited: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for case in cases:
        already_found = {_place(p) for p in analyze(case, dictionaries, read_text).participations}
        for participation in analyze(case, trial, read_text).participations:
            if _place(participation) in already_found:
                continue
            for s in suggestions:
                if _credits(s, participation.entity_name, participation.matched_text):
                    credited[s.suggestion_id].append((case.formatted_number, f"{case.formatted_number} doc {participation.sei_document_id}"
                                                                             f" p.{participation.page}: {participation.matched_text}"))
    return {s.suggestion_id: Impact(len(credited[s.suggestion_id]), len({c for c, _ in credited[s.suggestion_id]}),
                                    " | ".join(example for _, example in credited[s.suggestion_id][:MAX_EXAMPLES])) for s in suggestions}


def _place(participation) -> tuple[str, str, int]:
    return (normalize_for_matching(participation.entity_name or ""), participation.source_ref, participation.page)


def _credits(suggestion: Suggestion, entity_name: str, matched_text: str) -> bool:
    entity = suggestion.value if suggestion.field == NEW_ENTITY else suggestion.entity
    if normalize_for_matching(entity_name) != normalize_for_matching(entity):
        return False
    if suggestion.field == NEW_ENTITY:
        return True
    matched = normalize_for_matching(matched_text)
    return matched.endswith(normalize_for_matching(suggestion.value)) if suggestion.field == "dominio" else matched == normalize_for_matching(suggestion.value)


def with_impact(suggestion: Suggestion, impact: Impact) -> Suggestion:
    return replace(suggestion, impact_participations=impact.participations, impact_cases=impact.cases, examples=impact.examples)
