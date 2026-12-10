"""Terms on a page that the dictionary might be missing, found by code so the model only says what each one is.

Two kinds: a longer name that starts with a name or alias of the entity ("LCA Consultoria Econômica" next to "LCA"), and an
e-mail domain no entity has. Webmail and government domains are never candidates: they say nothing about who works where.
"""

import re
from dataclasses import dataclass

from text_tools.text_matching import normalize_for_matching
from case_timeline_builder.domain.dictionaries import Dictionaries, Entity

NAME, DOMAIN = "nome", "dominio"
MAX_EXTRA_WORDS = 4
_CAPITALIZED_WORD = r"[A-ZÀ-Ý][\w.&-]*"
_CONNECTOR = r"(?:de|do|da|dos|das|e|&)"
_EMAIL_DOMAIN = re.compile(r"@((?:[\w-]+\.)+[a-z]{2,})(?![\w-])", re.IGNORECASE)
_NEVER_CANDIDATE_DOMAINS = ("gmail.com", "hotmail.com", "outlook.com", "yahoo.com", "yahoo.com.br", "icloud.com", "live.com", "uol.com.br",
                            "bol.com.br", "terra.com.br", "gov.br")


@dataclass(frozen=True, slots=True)
class TermCandidate:
    form: str  # nome or dominio
    value: str


def term_candidates(page_text: str, entity: Entity, dictionaries: Dictionaries) -> list[TermCandidate]:
    """Names first, then domains, each once, in the order they appear."""
    known_names = {normalize_for_matching(term) for e in dictionaries.entities for term in (e.name, *e.aliases)}
    known_domains = {domain for e in dictionaries.entities for domain in e.domains}
    names = [value for value in _longer_names(page_text, entity) if normalize_for_matching(value) not in known_names]
    domains = [domain for domain in _domains(page_text) if not _belongs_to(domain, (*known_domains, *_NEVER_CANDIDATE_DOMAINS))]
    return [TermCandidate(NAME, v) for v in _unique(names)] + [TermCandidate(DOMAIN, d) for d in _unique(domains)]


def _longer_names(text: str, entity: Entity) -> list[str]:
    found = []
    for term in sorted((entity.name, *entity.aliases), key=len, reverse=True):
        pattern = re.compile(rf"(?<!\w)(?i:{re.escape(term)})(?:\s+(?:{_CONNECTOR}\s+)?{_CAPITALIZED_WORD}){{1,{MAX_EXTRA_WORDS}}}")
        found += [re.sub(r"\s+", " ", match.group(0)).rstrip(".") for match in pattern.finditer(text)]
    return found


def _domains(text: str) -> list[str]:
    return [match.group(1).lower().rstrip(".") for match in _EMAIL_DOMAIN.finditer(text)]


def _belongs_to(domain: str, known: tuple[str, ...]) -> bool:
    return any(domain == k or domain.endswith("." + k) for k in known)


def _unique(values: list[str]) -> list[str]:
    seen, kept = set(), []
    for value in values:
        if normalize_for_matching(value) not in seen:
            seen.add(normalize_for_matching(value))
            kept.append(value)
    return kept
