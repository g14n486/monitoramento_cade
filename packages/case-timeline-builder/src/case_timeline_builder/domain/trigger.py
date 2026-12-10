"""A trigger is data: what it reads, what it matches, what it fills and why it can be trusted."""

import re
from dataclasses import dataclass
from enum import StrEnum

from case_timeline_builder.domain.source_records import SourceKind
from text_tools.text_matching import normalize_for_matching


class TriggerStatus(StrEnum):
    OBSERVED = "observed"
    HYPOTHESIS = "hypothesis"
    SUSPENDED = "suspended"


@dataclass(frozen=True, slots=True)
class TriggerMatch:
    matched_text: str
    captures: dict[str, str]


@dataclass(frozen=True, slots=True)
class VariableFill:
    """How a trigger writes into one variable: fixed values, values captured from the text, the movement unit."""

    variable: str
    literals: tuple[tuple[str, str], ...] = ()
    captured: tuple[tuple[str, str], ...] = ()
    unit_as: str = ""

    def build_value(self, match: TriggerMatch, unit: str) -> dict[str, str]:
        value = dict(self.literals)
        value.update({key: match.captures.get(group, "") for key, group in self.captured})
        if self.unit_as:
            value[self.unit_as] = unit
        return value


@dataclass(frozen=True, slots=True)
class EventFill:
    """A dated fact the trigger announces: ``attribute`` says what changed (classe, rito...), ``to_value`` the new value.

    The value is a literal (``to_value``) or the text captured by ``to_group``; ``from_value`` is a literal and
    is empty for a trigger that only knows where the case arrived (the derived changes fill in where it came from).
    """

    event_type: str
    attribute: str = ""
    to_value: str = ""
    to_group: str = ""
    from_value: str = ""
    uppercase: bool = False

    def new_value(self, match: TriggerMatch) -> str:
        value = match.captures.get(self.to_group, "") if self.to_group else self.to_value
        return value.upper() if self.uppercase else value


@dataclass(frozen=True, slots=True)
class Trigger:
    """Declarative trigger.

    ``pattern`` is written for ``normalize_for_matching`` text (lowercase, no accents). A document-title
    trigger names a ``document_kind`` (the variables that read that kind get a row to fill); the other
    triggers carry ``fills`` that write values straight from metadata. ``status`` is derived, never
    declared: a trigger is OBSERVED only while a real (anonymized) sample matches it; synthetic samples
    document intent and never promote it.
    """

    trigger_id: str
    source: SourceKind
    pattern: re.Pattern[str]
    premises: tuple[str, ...]
    rationale: str
    document_kind: str = ""
    fills: tuple[VariableFill, ...] = ()
    events: tuple[EventFill, ...] = ()
    real_samples: tuple[str, ...] = ()
    synthetic_positives: tuple[str, ...] = ()
    negatives: tuple[str, ...] = ()
    supersedes: tuple[str, ...] = ()
    suspended: bool = False
    version: int = 1

    @property
    def status(self) -> TriggerStatus:
        if self.suspended:
            return TriggerStatus.SUSPENDED
        return TriggerStatus.OBSERVED if self.real_samples else TriggerStatus.HYPOTHESIS

    @property
    def claims(self) -> frozenset[str]:
        """What this trigger decides: two triggers only conflict when their claims intersect."""
        claimed = {fill.variable for fill in self.fills}
        if self.document_kind:
            claimed.add("document_kind")
        return frozenset(claimed)

    def match(self, text: str, normalized: str | None = None) -> TriggerMatch | None:
        """Match ``text``; pass its normalized form when matching many triggers against the same text."""
        found = self.pattern.search(normalized if normalized is not None else normalize_for_matching(text))
        if found is None:
            return None
        captures = {name: text[found.start(name):found.end(name)] for name in self.pattern.groupindex if found.group(name) is not None}
        return TriggerMatch(text[found.start():found.end()], captures)
