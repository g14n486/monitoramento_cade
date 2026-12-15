"""Which document types a run downloads: every one except those the configuration leaves out."""

import re
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class DocumentScope:
    """Skips a document whose type is a listed name, alone or followed by its number ("Ofício" and "Ofício 2573")."""

    skipped_types: tuple[str, ...]
    _skipped_pattern: re.Pattern[str] | None = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        names = "|".join(re.escape(name) for name in self.skipped_types)
        object.__setattr__(self, "_skipped_pattern", re.compile(rf"(?:{names})(?: \d+)?") if names else None)

    @classmethod
    def everything(cls) -> "DocumentScope":
        return cls(skipped_types=())

    def includes(self, document_type: str) -> bool:
        return self._skipped_pattern is None or self._skipped_pattern.fullmatch(document_type.strip()) is None
