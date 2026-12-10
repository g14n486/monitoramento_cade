"""The parts of a fill-in-the-blanks question ("O cavalo tem ___ patas"): what the code fills, what the model picks, what comes out.

The code finds the candidate and writes everything it already knows into the statement. The model only picks, for each
blank, one of the closed options (``nao_afirma`` is always one) and points at the numbered segments that prove it. The
question, in code, turns the picks into the row the database receives, or into no fact with the reason.
"""

from dataclasses import dataclass, field
from typing import Protocol

NOT_STATED = "nao_afirma"


@dataclass(frozen=True, slots=True)
class Blank:
    name: str
    options: tuple[str, ...]
    hint: str = ""

    @property
    def choices(self) -> tuple[str, ...]:
        """The options offered to the model: ``nao_afirma`` is always among them, so no answer has to be invented."""
        return self.options if NOT_STATED in self.options else (*self.options, NOT_STATED)


@dataclass(frozen=True, slots=True)
class ClozeSpec:
    """One question about one candidate: the statement with ``{blank}`` marks, the blanks, the facts given and what the evidence must contain."""

    statement: str
    blanks: tuple[Blank, ...]
    known: dict[str, object] = field(default_factory=dict)  # shown to the model as given, never asked
    priors: dict[str, object] = field(default_factory=dict)  # what is already supposed; shown only by protocols that do not blind the reading
    candidate: dict[str, object] = field(default_factory=dict)  # what the question needs to build the row (not shown)
    anchors: tuple[str, ...] = ()  # a cited segment must contain one of these (codes compared by digits, names by normalized text)
    anchor_by_digits: bool = False


@dataclass(frozen=True, slots=True)
class PackTarget:
    """Where the answer will be stored: the case, the item's key (``protocol:N#...``), the document and the build it came from."""

    case_number: str
    source_ref: str
    document: dict[str, object]
    document_sha256: str
    builder_logic_hash: str


@dataclass(frozen=True, slots=True)
class Derivation:
    """The row a set of picks proves, or None and why no fact follows (``nao_afirma``, a request instead of a decision...)."""

    row: dict[str, object] | None
    reason: str = ""


class ClozeQuestion(Protocol):
    variable: str
    prompt_version: str
    # The fields of the row that the model's picks decide, with their possible values (empty when open, e.g. a party's name).
    # The rest of the row is fixed by the item; a gold standard is compared on these fields only.
    decided_fields: dict[str, tuple[str, ...]]

    def derive(self, values: dict[str, str], candidate: dict[str, object]) -> Derivation:
        """The rule, in code, from the picks to the row."""
        ...

    def incompatibility(self, values: dict[str, str]) -> str:
        """Why these picks cannot be true together ("" when they can)."""
        ...
