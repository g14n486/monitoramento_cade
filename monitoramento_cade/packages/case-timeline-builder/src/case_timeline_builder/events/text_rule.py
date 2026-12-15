"""A rule that reads an event from the text of a document: in which kinds of document to look, the phrase that proves the fact and the value it gives.

Patterns are written for ``normalize_for_matching`` text. Like triggers, a rule is OBSERVED only while a real
(anonymized) sample from a collected case matches it; synthetic samples never promote it.
"""

import re
from dataclasses import dataclass

from case_timeline_builder.domain.trigger import TriggerStatus
from text_tools.text_matching import normalize_for_matching


@dataclass(frozen=True, slots=True)
class TextEventRule:
    rule_id: str
    event_type: str
    attribute: str
    profiles: tuple[str, ...]
    rite_stages: tuple[str, ...]  # the stages of the AC (event_vocabulary.RITE_STAGES) in which the rule still reads
    document_kinds: tuple[str, ...]
    pattern: re.Pattern[str]
    rationale: str
    to_group: str = ""
    to_value: str = ""
    from_value: str = ""
    premises: tuple[str, ...] = ()
    real_samples: tuple[str, ...] = ()
    synthetic_positives: tuple[str, ...] = ()
    negatives: tuple[str, ...] = ()

    @property
    def status(self) -> TriggerStatus:
        return TriggerStatus.OBSERVED if self.real_samples else TriggerStatus.HYPOTHESIS

    def applies_to_profile(self, profile: str) -> bool:
        return profile in self.profiles

    def reads_in_rite(self, stage: str) -> bool:
        return stage in self.rite_stages

    def find(self, normalized_page: str) -> re.Match[str] | None:
        return self.pattern.search(normalized_page)

    def new_value(self, match: re.Match[str]) -> str:
        return match.group(self.to_group) if self.to_group else self.to_value

    def matches_sample(self, sample: str) -> bool:
        return self.find(normalize_for_matching(sample)) is not None
