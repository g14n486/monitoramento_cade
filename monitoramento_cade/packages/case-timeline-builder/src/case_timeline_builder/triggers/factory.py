"""Compact constructors so each trigger module reads as a table of triggers."""

import re

from case_timeline_builder.domain.source_records import SourceKind
from case_timeline_builder.domain.trigger import EventFill, Trigger, VariableFill


def fill(variable: str, literals: dict[str, str] | None = None, captured: dict[str, str] | None = None, unit_as: str = "") -> VariableFill:
    """``captured`` maps a value key to the regex group that supplies it."""
    return VariableFill(variable, tuple((literals or {}).items()), tuple((captured or {}).items()), unit_as)


def event(event_type: str, attribute: str = "", to_value: str = "", to_group: str = "", uppercase: bool = False) -> EventFill:
    return EventFill(event_type, attribute, to_value, to_group, uppercase=uppercase)


def document_title_trigger(kind: str, regex: str, why: str, premises: tuple[str, ...] = ("P-01",), real: tuple[str, ...] = (),
                           synthetic: tuple[str, ...] = (), negatives: tuple[str, ...] = (), supersedes: tuple[str, ...] = (),
                           events: tuple[EventFill, ...] = ()) -> Trigger:
    return Trigger(f"document_title.{kind}", SourceKind.DOCUMENT_TITLE, re.compile(regex), premises, why, document_kind=kind, events=events,
                   real_samples=real, synthetic_positives=synthetic, negatives=negatives, supersedes=supersedes)


def movement_trigger(name: str, regex: str, why: str, premises: tuple[str, ...], fills: tuple[VariableFill, ...] = (),
                     real: tuple[str, ...] = (), synthetic: tuple[str, ...] = (), negatives: tuple[str, ...] = (),
                     events: tuple[EventFill, ...] = ()) -> Trigger:
    return Trigger(f"movement.{name}", SourceKind.MOVEMENT, re.compile(regex), premises, why, fills=fills, events=events,
                   real_samples=real, synthetic_positives=synthetic, negatives=negatives)


def case_type_trigger(name: str, regex: str, why: str, premises: tuple[str, ...], fills: tuple[VariableFill, ...],
                      real: tuple[str, ...] = (), synthetic: tuple[str, ...] = (), supersedes: tuple[str, ...] = (),
                      events: tuple[EventFill, ...] = (), negatives: tuple[str, ...] = ()) -> Trigger:
    return Trigger(f"case_type.{name}", SourceKind.CASE_TYPE, re.compile(regex), premises, why, fills=fills, events=events,
                   real_samples=real, synthetic_positives=synthetic, negatives=negatives, supersedes=supersedes)
