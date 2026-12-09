"""Everything the builder derives from one collected case: timeline rows, observations, relations and the parties they name."""

from dataclasses import dataclass

from cade_core.dictionaries import Dictionaries
from cade_core.models import StoredCase
from .case_documents import CaseDocument, TextReader, read_documents
from .entry_builder import build_timeline_entries
from .interested_parties import build_party_entries
from .observations import Observation, extract_observations
from .parties import ORIGIN_INTERESTED, Party, build_parties
from .participations import Participation, build_finders, find_participations
from .relation_entries import build_relation_entries
from .representation import parse_instrument
from .search_scope import OBSERVATION_DOCUMENT_KINDS, document_kinds_to_read
from .source_records import SourceRecord
from .timeline_entry import TimelineEntry


@dataclass(frozen=True, slots=True)
class CaseAnalysis:
    profile: str
    entries: tuple[TimelineEntry, ...]
    observations: tuple[Observation, ...]
    participations: tuple[Participation, ...]
    documents: tuple[CaseDocument, ...]
    parties: tuple[Party, ...]
    unrecognized_records: tuple[SourceRecord, ...]


def analyze_case(case: StoredCase, dictionaries: Dictionaries, read_text: TextReader) -> CaseAnalysis:
    built = build_timeline_entries(case)
    parties = build_parties(case.interested_parties, built.profile)
    documents = read_documents(case, document_kinds_to_read(built.profile, {entity.kind for entity in dictionaries.entities}), read_text)
    observations = extract_observations(documents, parties, case.interested_parties, frozenset(OBSERVATION_DOCUMENT_KINDS[built.profile]))
    instrument_rows, grantors, explained = _read_instruments(documents, dictionaries, parties, case.formatted_number)
    all_parties = (*parties, *grantors)
    mentions = find_participations(case, documents, built.profile, all_parties, build_finders(dictionaries), explained)
    participations = (*instrument_rows, *mentions)
    party_entries = build_party_entries(case, built.profile, parties, observations)
    entries = (*built.entries, *party_entries, *build_relation_entries(participations))
    ordered = tuple(sorted(entries, key=lambda e: (e.variable, e.effective_date, e.source_ref)))
    return CaseAnalysis(built.profile, ordered, observations, participations, documents, _referenced_parties(all_parties, case, observations, participations),
                        built.unrecognized_records)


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
    referenced |= {p.party_name for p in participations if p.party_name}
    return tuple(party for party in parties if party.name in referenced or party.origin == ORIGIN_INTERESTED)
