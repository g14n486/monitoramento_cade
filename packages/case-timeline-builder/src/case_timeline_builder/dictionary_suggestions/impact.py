"""What a suggestion would change, measured by the build's own analysis: participations it would create and in how many cases.

The trial dictionary is the current one with every suggestion added; each collected case is analysed as a build would,
nothing is written, and each participation is credited to the suggestion whose term it matched. Reading the texts comes
from the text cache; the cost is that of a build without writing.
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
        for participation in analyze(case, trial, read_text).participations:
            for s in suggestions:
                if _credits(s, participation.entity_name, participation.matched_text):
                    credited[s.suggestion_id].append((case.formatted_number, f"{case.formatted_number} doc {participation.sei_document_id}"
                                                                             f" p.{participation.page}: {participation.matched_text}"))
    return {s.suggestion_id: Impact(len(credited[s.suggestion_id]), len({c for c, _ in credited[s.suggestion_id]}),
                                    " | ".join(example for _, example in credited[s.suggestion_id][:MAX_EXAMPLES])) for s in suggestions}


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
