"""Timeline rows for the relations proven by documents: who represents whom, which consultancy advises whom."""

from case_timeline_builder.extraction.third_parties.participations import RELATION_ECONOMIC_ADVICE, RELATION_REPRESENTATION, Participation
from case_timeline_builder.domain.source_records import SourceKind
from case_timeline_builder.domain.timeline_entry import FILLED, TimelineEntry
from case_timeline_builder.domain.trigger import TriggerStatus
from case_timeline_builder.domain.evidence_strength import DIRECT

BUILDER_NAME = "case-timeline-builder"
VARIABLE_BY_RELATION = {RELATION_REPRESENTATION: "advogados_e_escritorios", RELATION_ECONOMIC_ADVICE: "consultorias_economicas"}


def build_relation_entries(participations: tuple[Participation, ...]) -> tuple[TimelineEntry, ...]:
    """One filled row per proven relation that applies to this case, pointing at the document that proves it."""
    entries = []
    for number, p in enumerate(p for p in participations if p.relation in VARIABLE_BY_RELATION and p.applies_to_case):
        entries.append(TimelineEntry(
            variable=VARIABLE_BY_RELATION[p.relation], status=FILLED,
            value={"entidade": p.entity_name or "", "pessoa": p.person_name, "oab": p.person_oab, "parte": p.party_name or "", "papel": p.role,
                   "base_da_parte": p.party_basis},
            effective_date=p.effective_date, date_basis="documento", source_kind=SourceKind.PARTICIPATION.value, source_ref=f"{p.source_ref}#relation{number}",
            source_document_id=p.sei_document_id, source_title=p.source_title, document_kind="", trigger_id=f"relation.{p.relation}",
            trigger_status=(TriggerStatus.OBSERVED if p.evidence_strength == DIRECT else TriggerStatus.HYPOTHESIS).value, matched_text=p.matched_text, filled_by=BUILDER_NAME))
    return tuple(entries)
