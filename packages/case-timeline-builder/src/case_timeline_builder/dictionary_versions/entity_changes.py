"""What changed in the law firms and consultancies between two versions: entities and their aliases, domains and people, one line each.

Entities are matched by their normalized name, like the loader does. A rename is a removal and an inclusion: the history
shows both, and the person who renamed knows why.
"""

from dataclasses import dataclass

from text_tools.text_matching import normalize_for_matching
from case_timeline_builder.domain.dictionaries import Entity

ENTITY_ADDED, ENTITY_REMOVED = "entidade_incluida", "entidade_removida"
TERM_ADDED, TERM_REMOVED = "termo_incluido", "termo_removido"
BY_A_PERSON = "pessoa"


@dataclass(frozen=True, slots=True)
class EntityChange:
    entity: str
    kind: str
    change: str
    term_kind: str = ""  # apelido, dominio or pessoa; empty for the entity itself
    value: str = ""
    origin: str = BY_A_PERSON  # pessoa, or ia when an accepted suggestion brought it
    evidence: str = ""  # for a suggestion: its document, page and segment


def entity_changes(before: tuple[Entity, ...], after: tuple[Entity, ...]) -> list[EntityChange]:
    old, new = _by_name(before), _by_name(after)
    changes: list[EntityChange] = []
    for key in sorted(old.keys() | new.keys()):
        if key not in old:
            changes.append(EntityChange(new[key].name, new[key].kind, ENTITY_ADDED))
        elif key not in new:
            changes.append(EntityChange(old[key].name, old[key].kind, ENTITY_REMOVED))
        changes.extend(_term_changes(new.get(key) or old[key], old.get(key), new.get(key)))
    return changes


def terms_of(entity: Entity) -> dict[str, tuple[str, ...]]:
    return {"apelido": entity.aliases, "dominio": entity.domains, "pessoa": entity.people}


def _term_changes(reference: Entity, old: Entity | None, new: Entity | None) -> list[EntityChange]:
    old_terms, new_terms = terms_of(old) if old else {}, terms_of(new) if new else {}
    changes = []
    for term_kind in ("apelido", "dominio", "pessoa"):
        before = {normalize_for_matching(v): v for v in old_terms.get(term_kind, ())}
        after = {normalize_for_matching(v): v for v in new_terms.get(term_kind, ())}
        changes += [EntityChange(reference.name, reference.kind, TERM_ADDED, term_kind, after[k]) for k in sorted(after.keys() - before.keys())]
        changes += [EntityChange(reference.name, reference.kind, TERM_REMOVED, term_kind, before[k]) for k in sorted(before.keys() - after.keys())]
    return changes


def _by_name(entities: tuple[Entity, ...]) -> dict[str, Entity]:
    return {normalize_for_matching(entity.name): entity for entity in entities}
