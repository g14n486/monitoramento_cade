"""The state of a case over time as intervals, so SQL can answer "which cases were in this rite on that day".

The precedence of evidence lives only in ``state_as_of``; the intervals are that function evaluated on every event date,
never a second implementation of it. An interval is valid on the days ``valid_from <= day < valid_to`` (open end: ``None``).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from case_timeline_builder.events.state_as_of import state_as_of

STATE_ATTRIBUTES = ("classe", "rito", "complexidade", "fase")


@dataclass(frozen=True, slots=True)
class StateInterval:
    attribute: str
    value: str
    valid_from: str
    valid_to: str | None
    basis_event: str
    sei_document_id: str


def state_intervals(events: Sequence[Mapping[str, object]]) -> tuple[StateInterval, ...]:
    days = sorted({str(e["occurred_on"])[:10] for e in events if e["occurred_on"] and not e["invalidated_by"]})
    finished: list[StateInterval] = []
    open_now: dict[str, StateInterval] = {}
    for day in days:
        state = state_as_of(events, day)
        for attribute in STATE_ATTRIBUTES:
            winner = state[attribute]
            current = open_now.get(attribute)
            if current is not None and winner is not None and _same_basis(current, winner):
                continue
            if current is not None:
                finished.append(replace(current, valid_to=day))
                del open_now[attribute]
            if winner is not None:
                open_now[attribute] = StateInterval(attribute, str(winner["valor"]), day, None, str(winner["pelo_evento"]), str(winner["sei_document_id"]))
    return (*finished, *open_now.values())


def _same_basis(interval: StateInterval, winner: Mapping[str, object]) -> bool:
    return (interval.value, interval.basis_event, interval.sei_document_id) == (str(winner["valor"]), str(winner["pelo_evento"]), str(winner["sei_document_id"]))
