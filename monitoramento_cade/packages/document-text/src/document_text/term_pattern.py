"""A pattern for a list of search terms: whole words, accents and case ignored, spaces of any width."""

import re

from document_text.text_matching import normalize_for_matching


def term_pattern(terms: tuple[str, ...]) -> re.Pattern[str]:
    alternatives = sorted({r"\s+".join(re.escape(word) for word in normalize_for_matching(term).split()) for term in terms}, key=len, reverse=True)
    return re.compile(r"(?<!\w)(?:" + "|".join(alternatives) + r")(?!\w)")
