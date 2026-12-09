"""Compact constructors so each trigger module reads as a table of triggers."""

import re

from ..source_records import SourceKind
from ..trigger import Trigger, VariableFill


def fill(variable: str, literals: dict[str, str] | None = None, captured: dict[str, str] | None = None, unit_as: str = "") -> VariableFill:
    """``captured`` maps a value key to the regex group that supplies it."""
    return VariableFill(variable, tuple((literals or {}).items()), tuple((captured or {}).items()), unit_as)


def document_title_trigger(kind: str, regex: str, why: str, premises: tuple[str, ...] = ("P-01",), real: tuple[str, ...] = (),
                           synthetic: tuple[str, ...] = (), negatives: tuple[str, ...] = (), supersedes: tuple[str, ...] = ()) -> Trigger:
    return Trigger(f"document_title.{kind}", SourceKind.DOCUMENT_TITLE, re.compile(regex), premises, why, document_kind=kind,
                   real_samples=real, synthetic_positives=synthetic, negatives=negatives, supersedes=supersedes)


def movement_trigger(name: str, regex: str, why: str, premises: tuple[str, ...], fills: tuple[VariableFill, ...] = (),
                     real: tuple[str, ...] = (), synthetic: tuple[str, ...] = (), negatives: tuple[str, ...] = ()) -> Trigger:
    return Trigger(f"movement.{name}", SourceKind.MOVEMENT, re.compile(regex), premises, why, fills=fills,
                   real_samples=real, synthetic_positives=synthetic, negatives=negatives)


def case_type_trigger(name: str, regex: str, why: str, premises: tuple[str, ...], fills: tuple[VariableFill, ...],
                      real: tuple[str, ...] = (), synthetic: tuple[str, ...] = (), supersedes: tuple[str, ...] = ()) -> Trigger:
    return Trigger(f"case_type.{name}", SourceKind.CASE_TYPE, re.compile(regex), premises, why, fills=fills,
                   real_samples=real, synthetic_positives=synthetic, supersedes=supersedes)
