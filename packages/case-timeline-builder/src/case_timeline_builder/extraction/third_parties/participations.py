"""Participation of dictionary entities (law firms, economic consultancies) in a case, traceable to the document.

Each row says who (entity and/or person), in which relation (representation, economic advice or mere mention),
for which party, and where: the document or movement, the page and the excerpt. The party is tied by the
narrowest evidence: the instrument that names it, the document's title (who filed it), the paragraph, and
last the whole document; when nothing ties it, the party stays empty and the participation is kept.
"""

import re
from dataclasses import dataclass, replace
from functools import cache

from case_timeline_builder.domain.source_records import SourceKind
from case_timeline_builder.domain.evidence_strength import DIRECT, INDICATION
from case_timeline_builder.domain.dictionaries import KIND_ECONOMIC_CONSULTANCY, KIND_LAW_FIRM, Dictionaries, Entity
from cade_case_store.models import StoredCase
from text_tools.text_matching import normalize_for_matching
from case_timeline_builder.extraction.case_documents import CaseDocument
from case_timeline_builder.extraction.third_parties.mention_roles import AUTHOR, CITED, role_of_mention
from case_timeline_builder.extraction.parties.parties import Party, name_pattern, parties_named_in, parties_named_or_grouped_in, parties_named_or_grouped_in_text
from case_timeline_builder.extraction.redaction import redact_email_users
from case_timeline_builder.extraction.search_scope import FILING_DOCUMENT_KINDS, PARTICIPATION_DOCUMENT_KINDS
from case_timeline_builder.extraction.text_blocks import context_around, paragraph_around

BY_NAME, BY_ALIAS, BY_PERSON, BY_DOMAIN, BY_INSTRUMENT = "nome", "apelido", "pessoa", "dominio", "instrumento"
IN_PARAGRAPH, IN_TITLE, IN_DOCUMENT, GRANTOR = "mesmo_paragrafo", "titulo", "mesmo_documento", "outorgante"
UNDETERMINED = "indeterminado"
RELATION_REPRESENTATION, RELATION_ECONOMIC_ADVICE, RELATION_MENTION = "representacao", "assessoria_economica", "mencao"
ROLE_FILING_BY_PARTY = "peca_da_parte"
CANDIDATES = "candidatas"  # party_basis of a mention that names several parties and proves none: one row, the parties beside it


@dataclass(frozen=True, slots=True)
class Participation:
    entity_name: str | None
    entity_kind: str | None
    person_name: str
    person_oab: str
    relation: str
    role: str
    party_name: str | None
    party_basis: str
    matched_by: str
    matched_text: str
    evidence_strength: str
    source_kind: str
    source_ref: str
    sei_document_id: str
    source_title: str
    effective_date: str
    page: int
    context: str
    referenced_process: str = ""
    applies_to_case: bool = True
    candidates: tuple[tuple[str, str], ...] = ()  # (party, basis) when party_basis is CANDIDATES


@dataclass(frozen=True, slots=True)
class EntityFinder:
    entity: Entity
    patterns: tuple[tuple[str, re.Pattern[str]], ...]


@cache
def build_finders(dictionaries: Dictionaries) -> tuple[EntityFinder, ...]:
    """Compile the patterns of every entity once per build."""
    finders = []
    for entity in dictionaries.entities:
        patterns = [(BY_NAME, name_pattern((entity.name,)))]
        patterns += [(BY_ALIAS, name_pattern(entity.aliases))] if entity.aliases else []
        patterns += [(BY_PERSON, name_pattern(entity.people))] if entity.people else []
        patterns += [(BY_DOMAIN, re.compile(r"@(?:[\w-]+\.)*(?:" + "|".join(re.escape(d) for d in entity.domains) + r")(?![\w-])"))] if entity.domains else []
        finders.append(EntityFinder(entity, tuple(patterns)))
    return tuple(finders)


def find_participations(case: StoredCase, documents: tuple[CaseDocument, ...], profile: str, parties: tuple[Party, ...],
                        finders: tuple[EntityFinder, ...], already_explained: frozenset[str] = frozenset()) -> tuple[Participation, ...]:
    """Mentions in titles and movements (always) and in the text of documents relevant to the profile.

    Documents in ``already_explained`` (instruments parsed structurally) are not searched again by text.
    """
    found: dict[tuple, Participation] = {}
    parties_of_document: dict[str, _PartiesOfDocument] = {}  # the same for every entity: computed once per document
    for finder in finders:
        relevant_kinds = PARTICIPATION_DOCUMENT_KINDS[profile][finder.entity.kind]
        rows = [*_in_titles(finder, documents, parties), *_in_movements(finder, case, parties)]
        for document in documents:
            if document.kind in relevant_kinds and document.source_ref not in already_explained:
                if document.source_ref not in parties_of_document:
                    parties_of_document[document.source_ref] = _parties_of(document, parties)
                rows += _in_text(finder, document, parties, parties_of_document[document.source_ref])
        for row in rows:
            _keep(found, row)
    return tuple(found.values())


def _keep(found: dict[tuple, Participation], row: Participation) -> None:
    """The first row of an identity stays; a later one with candidates adds the parties the first did not list."""
    key = _identity(row)
    kept = found.get(key)
    if kept is None:
        found[key] = row
    elif row.candidates:
        listed = {name for name, _ in kept.candidates}
        found[key] = replace(kept, candidates=(*kept.candidates, *(c for c in row.candidates if c[0] not in listed)))


def _identity(p: Participation) -> tuple:
    return (p.entity_name, p.source_ref, p.page, p.matched_by, normalize_for_matching(p.matched_text), p.party_name, p.relation, p.role)


def _matches(finder: EntityFinder, normalized: str):
    """Matches of the entity; one nested inside a longer one ("LCA" inside "LCA Consultores") is the same mention."""
    every = [(matched_by, m) for matched_by, pattern in finder.patterns for m in pattern.finditer(normalized)]
    kept: list[tuple[str, re.Match[str]]] = []
    for matched_by, match in sorted(every, key=lambda item: item[1].end() - item[1].start(), reverse=True):
        if not any(k.start() <= match.start() and match.end() <= k.end() for _, k in kept):
            kept.append((matched_by, match))
    yield from sorted(kept, key=lambda item: item[1].start())


def _classify(finder: EntityFinder, document_kind: str, role: str, party_names: tuple[tuple[str, str], ...]) -> tuple[str, str, tuple[tuple[str, str], ...]]:
    """(relation, role, parties) for a mention: authorship of an economic opinion, a filing by a party, or a plain mention."""
    if finder.entity.kind == KIND_ECONOMIC_CONSULTANCY and role == AUTHOR:
        return RELATION_ECONOMIC_ADVICE, role, party_names
    if finder.entity.kind == KIND_LAW_FIRM and document_kind in FILING_DOCUMENT_KINDS and role != CITED and any(b == IN_TITLE for _, b in party_names):
        return RELATION_REPRESENTATION, ROLE_FILING_BY_PARTY, tuple(pn for pn in party_names if pn[1] == IN_TITLE)
    return RELATION_MENTION, role, party_names


def _make(finder: EntityFinder, matched_by: str, text: str, match: re.Match[str], relation: str, role: str, parties: tuple[tuple[str, str], ...],
          **source: object) -> list[Participation]:
    shown = text[match.start():match.end()]
    strength = INDICATION if matched_by == BY_DOMAIN or source["source_kind"] == SourceKind.MOVEMENT else DIRECT
    context = redact_email_users(context_around(text, match.start(), match.end()))
    person = shown if matched_by == BY_PERSON else ""
    if relation == RELATION_MENTION and len(parties) > 1:  # a mention is one fact: not one row per party it may be about
        return [Participation(finder.entity.name, finder.entity.kind, person, "", relation, role, None, CANDIDATES, matched_by, shown, strength,
                              context=context, candidates=parties, **source)]
    return [Participation(finder.entity.name, finder.entity.kind, person, "", relation, role, party, basis, matched_by, shown, strength,
                          context=context, **source) for party, basis in parties or ((None, UNDETERMINED),)]


def _in_titles(finder: EntityFinder, documents: tuple[CaseDocument, ...], parties: tuple[Party, ...]) -> list[Participation]:
    result: list[Participation] = []
    for document in documents:
        normalized = normalize_for_matching(document.title)
        named = tuple((name, IN_TITLE) for name in parties_named_or_grouped_in(normalized, parties))
        for matched_by, match in _matches(finder, normalized):
            result += _make(finder, matched_by, document.title, match, RELATION_MENTION, role_of_mention(normalized, match.start()), named,
                            source_kind=SourceKind.DOCUMENT_TITLE, source_ref=document.source_ref, sei_document_id=document.sei_document_id,
                            source_title=document.title, effective_date=document.date, page=0)
    return result


def _in_movements(finder: EntityFinder, case: StoredCase, parties: tuple[Party, ...]) -> list[Participation]:
    result: list[Participation] = []
    for movement in case.movements:
        normalized = normalize_for_matching(movement.description)
        named = tuple((name, IN_TITLE) for name in parties_named_or_grouped_in(normalized, parties))
        for matched_by, match in _matches(finder, normalized):
            result += _make(finder, matched_by, movement.description, match, RELATION_MENTION, role_of_mention(normalized, match.start()), named,
                            source_kind=SourceKind.MOVEMENT, source_ref=f"movement:{movement.sei_movement_id}", sei_document_id=movement.referenced_document_id,
                            source_title=redact_email_users(movement.description), effective_date=movement.occurred_at, page=0)
    return result


@dataclass(frozen=True, slots=True)
class _PartiesOfDocument:
    in_title: tuple[tuple[str, str], ...]
    anywhere: tuple[tuple[str, str], ...]


def _parties_of(document: CaseDocument, parties: tuple[Party, ...]) -> _PartiesOfDocument:
    return _PartiesOfDocument(tuple((n, IN_TITLE) for n in parties_named_or_grouped_in_text(document.title, parties)),
                              tuple((n, IN_DOCUMENT) for n in parties_named_in(" ".join(document.normalized_pages), parties)))


def _in_text(finder: EntityFinder, document: CaseDocument, parties: tuple[Party, ...], of_document: _PartiesOfDocument) -> list[Participation]:
    result: list[Participation] = []
    title_parties, document_parties = of_document.in_title, of_document.anywhere
    for page_number, (page_text, normalized) in enumerate(zip(document.pages, document.normalized_pages, strict=True), start=1):
        for matched_by, match in _matches(finder, normalized):
            near = tuple((n, IN_PARAGRAPH) for n in parties_named_or_grouped_in(paragraph_around(normalized, match.start(), match.end()), parties))
            # Who filed a document (its title) comes before who is merely named near the mention.
            named = title_parties or near or document_parties
            relation, role, tied = _classify(finder, document.kind, role_of_mention(normalized, match.start()), named)
            result += _make(finder, matched_by, page_text, match, relation, role, tied, source_kind=SourceKind.DOCUMENT_TEXT, source_ref=document.source_ref,
                            sei_document_id=document.sei_document_id, source_title=document.title, effective_date=document.date, page=page_number)
    return result
