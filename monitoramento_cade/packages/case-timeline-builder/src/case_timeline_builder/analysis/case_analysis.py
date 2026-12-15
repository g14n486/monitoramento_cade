"""Everything the builder derives from one collected case: timeline rows, observations, relations and the parties they name."""

from dataclasses import dataclass

from case_timeline_builder.checks.context_checks import ContextCheck, check_context
from case_timeline_builder.checks.format_checks import check_formats
from case_timeline_builder.domain.dictionaries import Dictionaries
from cade_case_store.models import StoredCase
from case_timeline_builder.extraction.case_documents import CaseDocument, TextReader, read_documents
from case_timeline_builder.events.chronology import build_chronology
from case_timeline_builder.events.timeline_event import TimelineEvent
from case_timeline_builder.entries.entry_builder import build_timeline_entries
from case_timeline_builder.entries.entry_invalidation import cancellations_by_document
from case_timeline_builder.extraction.parties.interested_parties import build_party_entries
from case_timeline_builder.extraction.topic_passages import TopicPassage, topic_passages as find_topic_passages
from case_timeline_builder.extraction.values.citations import CaseCitation, case_citations
from case_timeline_builder.extraction.values.observations import Observation, extract_observations
from case_timeline_builder.extraction.parties.parties import ORIGIN_INTERESTED, Party, build_parties, parties_named_in
from case_timeline_builder.extraction.parties.party_roles import PartyRole, find_party_roles
from case_timeline_builder.extraction.third_parties.participations import Participation, build_finders, find_participations
from case_timeline_builder.extraction.third_parties.relation_entries import build_relation_entries
from case_timeline_builder.extraction.third_parties.representation import parse_instrument
from case_timeline_builder.analysis.reading_scope import document_kinds_to_read
from case_timeline_builder.extraction.search_scope import DECISION_DOCUMENT_KINDS, OBSERVATION_DOCUMENT_KINDS
from case_timeline_builder.extraction.values.citation_mentions import CitationMention, find_citation_mentions
from case_timeline_builder.domain.source_records import SourceRecord
from case_timeline_builder.domain.timeline_entry import TimelineEntry
from case_timeline_builder.domain.signatures import DocumentSignature, document_signatures


@dataclass(frozen=True, slots=True)
class CaseAnalysis:
    profile: str
    entries: tuple[TimelineEntry, ...]
    observations: tuple[Observation, ...]
    participations: tuple[Participation, ...]
    events: tuple[TimelineEvent, ...]
    documents: tuple[CaseDocument, ...]
    parties: tuple[Party, ...]
    party_roles: tuple[PartyRole, ...]
    unrecognized_records: tuple[SourceRecord, ...]
    citations: tuple[CaseCitation, ...] = ()
    topic_passages: tuple[TopicPassage, ...] = ()
    citation_mentions: tuple[CitationMention, ...] = ()
    context_checks: tuple[ContextCheck, ...] = ()
    signatures: tuple[DocumentSignature, ...] = ()


def analyze_case(case: StoredCase, dictionaries: Dictionaries, read_text: TextReader) -> CaseAnalysis:
    parties_named_in.cache_clear()  # its answers are about this case's texts and parties: never reused by the next case, and a document can be 600 KB
    built = build_timeline_entries(case)
    parties = build_parties(case.interested_parties, built.profile)
    documents = read_documents(case, document_kinds_to_read(built.profile, {entity.kind for entity in dictionaries.entities}), read_text)
    instrument_rows, grantors, explained = _read_instruments(documents, dictionaries, parties, case.formatted_number)
    all_parties = (*parties, *grantors)
    # Grantors (the companies a power of attorney names) are read first so a CNPJ written next to one is tied to it.
    observations = extract_observations(documents, all_parties, case.interested_parties, frozenset(OBSERVATION_DOCUMENT_KINDS[built.profile]))
    mentions = find_participations(case, documents, built.profile, all_parties, build_finders(dictionaries), explained)
    participations = (*instrument_rows, *mentions)
    party_roles = find_party_roles(documents, parties)
    party_entries = build_party_entries(case, built.profile, parties, observations, party_roles)
    entries = (*built.entries, *party_entries, *build_relation_entries(participations))
    ordered = tuple(sorted(entries, key=lambda e: (e.variable, e.effective_date, e.source_ref)))
    events = build_chronology(case, documents, built.profile, cancellations_by_document(built.entries, case))
    return CaseAnalysis(built.profile, ordered, observations, participations, events, documents, _referenced_parties(all_parties, case, observations, participations),
                        party_roles, built.unrecognized_records,
                        case_citations(case.formatted_number, (r.normalized_number for r in case.related_cases), observations),
                        find_topic_passages(documents, dictionaries.analysis_topics),
                        find_citation_mentions(case.formatted_number, _citing_documents(documents, built.profile)),
                        (*check_context(case.formatted_number, events, observations), *check_formats(observations, dictionaries)),
                        document_signatures(case.movements))


def _citing_documents(documents: tuple[CaseDocument, ...], profile: str) -> tuple[CaseDocument, ...]:
    """Where a citation is counted: the documents read for observations plus those in which the authority states its reasoning."""
    kinds = {*OBSERVATION_DOCUMENT_KINDS[profile], *DECISION_DOCUMENT_KINDS}
    return tuple(d for d in documents if d.kind in kinds)


def _read_instruments(documents, dictionaries, parties, case_number):
    rows: list[Participation] = []
    grantors: dict[str, Party] = {}
    explained: set[str] = set()
    for document in documents:
        found, new_parties = parse_instrument(document, dictionaries, parties, case_number)
        if found:
            rows += found
            explained.add(document.source_ref)
        grantors.update({party.name: party for party in new_parties})
    return rows, tuple(grantors.values()), frozenset(explained)


def _referenced_parties(parties: tuple[Party, ...], case: StoredCase, observations, participations) -> tuple[Party, ...]:
    """The case's interested parties plus every other party some observation or participation points to."""
    referenced = {*case.interested_parties}
    referenced |= {o.subject for o in observations if o.subject} | {name for o in observations for name in o.candidates}
    referenced |= {p.party_name for p in participations if p.party_name} | {name for p in participations for name, _ in p.candidates}
    return tuple(party for party in parties if party.name in referenced or party.origin == ORIGIN_INTERESTED)
