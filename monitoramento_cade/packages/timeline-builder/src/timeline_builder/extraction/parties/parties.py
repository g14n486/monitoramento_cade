"""Parties of a case: the interested parties of the case (from the database), findable in free text.

All matching runs on text normalized once (``normalize_for_matching`` keeps the length, so offsets found in
the normalized text point at the same place in the original).
"""

import re
from dataclasses import dataclass
from functools import lru_cache

from document_text.text_matching import normalize_for_matching

_LEGAL_SUFFIX = re.compile(r"[\s,]+(?:s\.?\s?/?a\.?|ltda\.?|eireli|me|epp)\s*$", re.IGNORECASE)
ORIGIN_INTERESTED, ORIGIN_GRANTOR = "interessado", "outorgante"
# A collective word that stands for every party of the group ("as Requerentes" = the notifying parties of an AC).
GROUP_PATTERNS: dict[str, re.Pattern[str]] = {
    "requerentes": re.compile(r"(?<!\w)requerentes?(?!\w)"),
    "representadas": re.compile(r"(?<!\w)representadas?(?!\w)"),
}
_PARTY_LOOKUPS_KEPT = 2048  # distinct (text, parties) answers kept; a build of 10 cases asks about ~9 thousand texts, many of them twice or more
GROUP_BY_PROFILE = {"ac": "requerentes", "pp": "representadas", "ia": "representadas", "pa": "representadas"}


@dataclass(frozen=True, slots=True)
class Party:
    name: str
    pattern: re.Pattern[str]
    origin: str = ORIGIN_INTERESTED
    group: str = ""


def name_pattern(names: tuple[str, ...]) -> re.Pattern[str]:
    """Whole-word match of any name, ignoring accents and case (the normalized text keeps positions)."""
    alternatives = sorted({_loose_spaces(re.escape(normalize_for_matching(v))) for name in names for v in name_variants(name)}, key=len, reverse=True)
    return re.compile(r"(?<!\w)(?:" + "|".join(alternatives) + r")(?!\w)")


def _loose_spaces(escaped: str) -> str:
    """A space after a period is optional ("EBAZAR.COM.BR. LTDA" is also written "EBAZAR.COM.BR.LTDA."); any other run of spaces is one or more."""
    return escaped.replace("\\.\\ ", "\\.\\s*").replace("\\ ", "\\s+")


def name_variants(name: str) -> tuple[str, ...]:
    """The name as written and without its legal suffix ("Sports Media Entertainment S.A." also as "Sports Media Entertainment")."""
    stripped = _LEGAL_SUFFIX.sub("", name.strip())
    return (name.strip(), stripped) if stripped and stripped != name.strip() else (name.strip(),)


_LEGAL_SUFFIX_TOKENS = (("s", "a"), ("sa",), ("ltda",), ("eireli",), ("me",), ("epp",))


def party_key(name: str) -> str:
    """The same company under its different spellings ("TIM S A", "Tim S.A.", "TIM S/A" -> "tim"), for grouping across cases.

    Only case, accents, punctuation and a final legal suffix (S.A., Ltda, ...) are ignored: two names that differ in any word keep
    different keys, so no two companies are merged by guess. A SAF keeps its "SAF": it is not the association it came from.
    """
    tokens = re.sub(r"[^0-9a-z]+", " ", normalize_for_matching(name)).split()
    for suffix in _LEGAL_SUFFIX_TOKENS:
        if len(tokens) > len(suffix) and tuple(tokens[-len(suffix):]) == suffix:
            tokens = tokens[:-len(suffix)]
            break
    return " ".join(tokens)


def build_parties(interested_parties: tuple[str, ...], profile: str = "") -> tuple[Party, ...]:
    """One party per interested party of the case, as collected from the SEI."""
    group = GROUP_BY_PROFILE.get(profile, "")
    return tuple(Party(name, name_pattern((name,)), ORIGIN_INTERESTED, group) for name in interested_parties)


@lru_cache(maxsize=_PARTY_LOOKUPS_KEPT)
def parties_named_in(normalized_text: str, parties: tuple[Party, ...]) -> tuple[str, ...]:
    """Names of the parties found by name in already-normalized text.

    Memoized: a build asks this of the same paragraph or document several times (once per value and per entity found
    in it), and each ask runs one search per party over the whole text.
    """
    return tuple(party.name for party in parties if party.pattern.search(normalized_text))


def parties_named_or_grouped_in(normalized_text: str, parties: tuple[Party, ...]) -> tuple[str, ...]:
    """Like ``parties_named_in``, plus every party of a group the text names ("Petição Requerentes" = all notifying parties).

    Only for short, specific texts (titles, movements, one paragraph): a whole document says "Requerentes" everywhere.
    """
    named = list(parties_named_in(normalized_text, parties))
    for group, pattern in GROUP_PATTERNS.items():
        if pattern.search(normalized_text):
            named += [party.name for party in parties if party.group == group and party.name not in named]
    return tuple(named)


def parties_named_or_grouped_in_text(text: str, parties: tuple[Party, ...]) -> tuple[str, ...]:
    return parties_named_or_grouped_in(normalize_for_matching(text), parties)

