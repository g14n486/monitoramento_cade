"""Whether a piece of text contains the item a question is about: codes compared by their digits, names by normalized text.

Used twice with the same rule: to choose the segments shown around an item, and to check that the evidence a model cites
holds the item (a CNAE "47.11-3-02" and "4711-3/02" are the same code; "LCA" matches "lca" without accents or case).
"""

import re
from collections.abc import Sequence

from document_text.text_matching import normalize_for_matching

_NON_DIGITS = re.compile(r"\D")


def holds_anchor(text: str, anchors: Sequence[str], by_digits: bool) -> bool:
    if not anchors:
        return True
    squeezed = _squeeze(text, by_digits)
    return any(wanted and wanted in squeezed for wanted in (_squeeze(anchor, by_digits) for anchor in anchors))


def _squeeze(text: str, by_digits: bool) -> str:
    return _NON_DIGITS.sub("", text) if by_digits else " ".join(normalize_for_matching(text).split())
