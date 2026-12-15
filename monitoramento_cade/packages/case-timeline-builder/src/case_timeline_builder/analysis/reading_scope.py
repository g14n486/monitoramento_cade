"""Which document kinds to read for a case: what the parties' identification, the dictionary entities and the text rules call for."""

from case_timeline_builder.events.text_rules import RULE_DOCUMENT_KINDS
from case_timeline_builder.extraction.parties.party_roles import ROLE_CAPTION_KINDS
from case_timeline_builder.extraction.search_scope import DECISION_DOCUMENT_KINDS, OBSERVATION_DOCUMENT_KINDS, PARTICIPATION_DOCUMENT_KINDS


def document_kinds_to_read(profile: str, entity_kinds: set[str]) -> frozenset[str]:
    """Every kind whose text is needed: the parties' identification, what the dictionary entities call for, what the event rules read and where case law is cited."""
    kinds = set(OBSERVATION_DOCUMENT_KINDS[profile]) | RULE_DOCUMENT_KINDS | set(ROLE_CAPTION_KINDS) | set(DECISION_DOCUMENT_KINDS)
    for entity_kind in entity_kinds:
        kinds.update(PARTICIPATION_DOCUMENT_KINDS[profile][entity_kind])
    return frozenset(kinds)
