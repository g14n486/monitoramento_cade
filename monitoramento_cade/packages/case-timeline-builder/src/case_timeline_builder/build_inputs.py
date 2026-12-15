"""What a case's derived rows depend on, so a build can leave alone a case whose inputs did not change.

The mark of a case hashes everything its analysis sees: the stored case (page, protocols with their file sha256,
movements, parties) and the build context (rules, dictionaries, code commit, text extractors). Code with uncommitted
changes has no stable identity, so it gives no context and every case is analyzed again.

The one input that is not stored is the day: the summary holds the state of the case on the day of the build. That
state only changes on the date of a fact recorded for a later day, so the mark is valid until then.
"""

import dataclasses
import hashlib
import json
from collections.abc import Iterable, Mapping

from cade_case_store.models import StoredCase
from run_toolkit.code_version import CodeVersion
from case_timeline_builder.domain.version import LOGIC_VERSION
from case_timeline_builder.extraction.document_text import HTML_EXTRACTOR, extractor_for


def build_context(logic_hash: str, dictionaries_fingerprint: str, code: CodeVersion) -> str:
    """The identity of everything but the case; "" when the code has no stable identity (no commit, or uncommitted changes)."""
    if code.modified or not code.git_commit:
        return ""
    return "|".join((logic_hash, LOGIC_VERSION, dictionaries_fingerprint, code.git_commit, extractor_for("pdf"), HTML_EXTRACTOR))


def case_input_hash(case: StoredCase, context: str) -> str:
    """"" (never equal to a stored mark) when there is no context."""
    if not context:
        return ""
    stored = json.dumps(dataclasses.asdict(case), sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(f"{context}\n{stored}".encode("utf-8")).hexdigest()


def valid_until(events: Iterable[Mapping[str, object]], as_of: str) -> str:
    """The first day, after ``as_of``, on which a fact of the case takes effect; "" when there is none."""
    later = [day for day in (str(e["occurred_on"])[:10] for e in events) if day > as_of]
    return min(later, default="")


def is_unchanged(input_hash: str, stored: tuple[str, str] | None, as_of: str) -> bool:
    """The stored (hash, valid_until) of the case still holds for this build."""
    if not input_hash or stored is None:
        return False
    stored_hash, until = stored
    return stored_hash == input_hash and (not until or as_of < until)
