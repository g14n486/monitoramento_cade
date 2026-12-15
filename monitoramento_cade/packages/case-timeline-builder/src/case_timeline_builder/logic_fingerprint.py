"""One hash for everything that decides what the table says, so stored rows can be recognized as stale."""

import hashlib
from collections.abc import Iterable

from case_timeline_builder.events.text_rules import TEXT_EVENT_RULES
from case_timeline_builder.domain.trigger import Trigger
from case_timeline_builder.domain.variables import VARIABLES
from case_timeline_builder.domain.version import LOGIC_VERSION
from case_timeline_builder.extraction.reading_table import ReadingTable
from case_timeline_builder.extraction.search_scope import READING_TABLE


def logic_fingerprint(triggers: Iterable[Trigger], logic_version: str = LOGIC_VERSION, reading: ReadingTable = READING_TABLE) -> str:
    """Triggers (source, pattern, fills, events, status, precedence), text rules (with their profiles), what each profile reads,
    the variable catalogue and the manual logic version. Samples are left out: adding one never makes stored rows stale."""
    trigger_lines = sorted(
        "|".join((t.trigger_id, str(t.version), t.source.value, t.pattern.pattern, t.document_kind, repr(t.fills), repr(t.events), t.status.value,
                  ",".join(t.supersedes)))
        for t in triggers
    )
    variable_lines = [repr((v.key, v.applies_to, v.source_document_kinds, v.premises)) for v in VARIABLES]
    rule_lines = sorted(repr((r.rule_id, r.event_type, r.attribute, r.profiles, r.rite_stages, r.document_kinds, r.pattern.pattern, r.to_group, r.to_value, r.from_value, r.status.value)) for r in TEXT_EVENT_RULES)
    return hashlib.sha256("\n".join([logic_version, *trigger_lines, *variable_lines, *rule_lines, *reading.fingerprint_lines()]).encode("utf-8")).hexdigest()
