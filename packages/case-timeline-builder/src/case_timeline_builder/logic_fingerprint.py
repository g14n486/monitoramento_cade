"""One hash for everything that decides what the table says, so stored rows can be recognized as stale."""

import hashlib
from collections.abc import Iterable

from .trigger import Trigger
from .variables import VARIABLES
from .version import LOGIC_VERSION


def logic_fingerprint(triggers: Iterable[Trigger], logic_version: str = LOGIC_VERSION) -> str:
    """Triggers (source, pattern, fills, status, precedence), variable catalogue and the manual logic version."""
    trigger_lines = sorted(
        "|".join((t.trigger_id, str(t.version), t.source.value, t.pattern.pattern, t.document_kind, repr(t.fills), t.status.value,
                  ",".join(t.supersedes)))
        for t in triggers
    )
    variable_lines = [repr((v.key, v.applies_to, v.source_document_kinds, v.premises)) for v in VARIABLES]
    return hashlib.sha256("\n".join([logic_version, *trigger_lines, *variable_lines]).encode("utf-8")).hexdigest()
