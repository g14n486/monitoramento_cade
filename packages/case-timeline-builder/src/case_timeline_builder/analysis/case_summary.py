"""One row per case with what a dashboard needs at a glance, derived from the case, its chronology and its relations.

Every field says where it comes from or stays empty: a rite nobody proved is ``None``, not a guess; a complexity nobody
declared is ``None``, not "no" (P-20: the absence of a fact is not proof it did not happen). Counts of documents and
units are facts of the public record and are never empty. Percentages of completion and deadlines are not computed
here (P-24; suspensions of the legal deadline are not collected).
"""

import collections
from dataclasses import dataclass
from datetime import date

from case_timeline_builder.analysis.case_analysis import CaseAnalysis
from case_timeline_builder.domain.event_vocabulary import ARCHIVED, FINAL_JUDGMENT, RITE_CHANGED, CLASS_CHANGED, COMPLEXITY_DECLARED
from case_timeline_builder.events.state_as_of import state_as_of
from case_timeline_builder.events.timeline_event import TimelineEvent
from cade_case_store.models import StoredCase

DEE_UNIT = "DEE"
MEETING_DOCUMENT_KIND = "lista_presenca"
ECONOMIC_ADVICE, REPRESENTATION = "assessoria_economica", "representacao"
_CLASS_OF_PROFILE = {"ac": "AC", "apac": "APAC", "consulta": "CONSULTA"}


@dataclass(frozen=True, slots=True)
class CaseSummary:
    case_class: str | None
    case_class_basis: str | None
    rite: str | None
    rite_basis: str | None
    class_change_count: int
    rite_change_count: int
    complexo: int | None
    complexity_declared_on: str | None
    phase: str | None
    phase_since: str | None
    opened_on: str
    closed_on: str | None
    closing_basis: str | None
    days_to_closing: int | None
    protocol_count: int
    movement_count: int
    meeting_document_count: int
    dee_involved: int
    economic_advisor_count: int
    law_firm_count: int
    interested_party_count: int
    declared_sector_cnae: str | None
    operation_nature: str | None
    last_movement_at: str | None
    last_movement_unit: str | None
    state_as_of: str


def summarize_case(case: StoredCase, analysis: CaseAnalysis, as_of: str) -> CaseSummary:
    state = state_as_of([e.as_row() for e in analysis.events], as_of)
    valid = [e for e in analysis.events if not e.is_invalidated]
    closed_on, closing_basis = _closing(valid, state["fase"])
    opened_on = case.registration_date[:10]
    case_class, case_class_basis = _value(state["classe"]), _basis(state["classe"])
    if case_class is None and analysis.profile in _CLASS_OF_PROFILE:  # an AC, APAC or consulta has no instauração: the kind of case says the class
        case_class, case_class_basis = _CLASS_OF_PROFILE[analysis.profile], "perfil_do_tipo_cadastral"
    last = max(case.movements, key=lambda m: m.occurred_at, default=None)
    return CaseSummary(
        case_class=case_class, case_class_basis=case_class_basis,
        rite=_value(state["rito"]), rite_basis=_basis(state["rito"]),
        class_change_count=_count(valid, CLASS_CHANGED), rite_change_count=_count(valid, RITE_CHANGED),
        complexo=1 if _count(valid, COMPLEXITY_DECLARED) else None, complexity_declared_on=_since(state["complexidade"]),
        phase=_value(state["fase"]), phase_since=_since(state["fase"]),
        opened_on=opened_on, closed_on=closed_on, closing_basis=closing_basis, days_to_closing=_days_between(opened_on, closed_on),
        protocol_count=len(case.protocols), movement_count=len(case.movements),
        meeting_document_count=sum(d.kind == MEETING_DOCUMENT_KIND for d in analysis.documents),
        dee_involved=int(any(p.unit == DEE_UNIT for p in case.protocols) or any(m.unit == DEE_UNIT for m in case.movements)),
        economic_advisor_count=_entities(analysis, ECONOMIC_ADVICE), law_firm_count=_entities(analysis, REPRESENTATION),
        interested_party_count=len(case.interested_parties), declared_sector_cnae=_declared(analysis, "setor_declarado"), operation_nature=_declared(analysis, "natureza_da_operacao"),
        last_movement_at=last.occurred_at if last else None, last_movement_unit=last.unit if last else None, state_as_of=as_of)


def _value(found: dict[str, object] | None) -> str | None:
    return str(found["valor"]) if found else None


def _basis(found: dict[str, object] | None) -> str | None:
    return str(found["pelo_evento"]) if found else None


def _since(found: dict[str, object] | None) -> str | None:
    return str(found["desde"])[:10] if found else None


def _count(events: list[TimelineEvent], event_type: str) -> int:
    return sum(e.event_type == event_type for e in events)


def _closing(valid: list[TimelineEvent], phase: dict[str, object] | None) -> tuple[str | None, str | None]:
    """The latest fact that closes the case: an archiving or a final judgment.

    The end of the SG phase (``encerramento``, "Despacho SG Encerramento PA") closes the phase only: the case goes on to the Tribunal.
    """
    closes_the_case = phase and phase["valor"] == "encerrada" and _basis(phase) == ARCHIVED
    candidates = [(_since(phase), _basis(phase))] if closes_the_case else []
    candidates += [(e.occurred_on[:10], e.event_type) for e in valid if e.event_type == FINAL_JUDGMENT and e.occurred_on]
    return max(candidates, default=(None, None))


def _days_between(start: str, end: str | None) -> int | None:
    return (date.fromisoformat(end) - date.fromisoformat(start)).days if end and start else None


def _entities(analysis: CaseAnalysis, relation: str) -> int:
    return len({p.entity_name for p in analysis.participations if p.relation == relation and p.applies_to_case and p.entity_name})


def _declared(analysis: CaseAnalysis, kind: str) -> str | None:
    """What the edital declares, once: the value most documents agree on, ties broken by the value itself so a rebuild never flips."""
    counts = collections.Counter(o.value for o in analysis.observations if o.kind == kind)
    return min(counts, key=lambda value: (-counts[value], value)) if counts else None
