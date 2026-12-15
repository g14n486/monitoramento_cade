import unittest
from datetime import date, timedelta
from pathlib import Path

from cade_case_store.database import open_database
from case_timeline_builder.analysis.case_analysis import analyze_case
from case_timeline_builder.domain.dictionaries import Dictionaries
from case_timeline_builder.events.state_as_of import state_as_of
from case_timeline_builder.events.state_intervals import STATE_ATTRIBUTES, state_intervals
from case_timeline_extraction_helpers import case_with

PP = "Finalístico: Procedimento Preparatório de Inquérito Administrativo para Apuração de Infrações à Ordem Econômica"
ROOT = Path(__file__).resolve().parents[3]
DATABASE = ROOT / "var" / "data" / "cade.sqlite3"
TITLES = (("Despacho SG Instauração PP 1", "2022-01-10"), ("Despacho SG Instauração IA 2", "2023-01-10"), ("Despacho SG Arquivamento IA 8", "2023-06-20"),
          ("Despacho SG Instauração PA 9", "2024-02-01"))


def rows_of(titles=TITLES):
    case, read_text = case_with(titles, type_label=PP)
    return [event.as_row() for event in analyze_case(case, Dictionaries(), read_text).events]


def covering(intervals, attribute: str, day: str):
    found = [i for i in intervals if i.attribute == attribute and i.valid_from <= day and (i.valid_to is None or day < i.valid_to)]
    assert len(found) <= 1, f"two intervals of {attribute} cover {day}"
    return found[0] if found else None


def one_day_before(day: str) -> str:
    return (date.fromisoformat(day) - timedelta(days=1)).isoformat()


class StateIntervalTests(unittest.TestCase):
    def test_the_class_changes_are_intervals_that_hand_over_on_the_day_of_the_event(self) -> None:
        classes = [(i.value, i.valid_from, i.valid_to) for i in state_intervals(rows_of()) if i.attribute == "classe"]
        self.assertEqual(classes, [("PP", "2022-01-10", "2023-01-10"), ("IA", "2023-01-10", "2024-02-01"), ("PA", "2024-02-01", None)])

    def test_each_interval_names_the_event_and_document_it_comes_from(self) -> None:
        first = covering(state_intervals(rows_of()), "classe", "2022-06-01")
        self.assertEqual((first.basis_event, first.sei_document_id), ("instauracao", "1000"))

    def test_on_every_event_date_and_the_day_before_the_interval_equals_the_state_as_of(self) -> None:
        rows, intervals = rows_of(), state_intervals(rows_of())
        days = sorted({str(r["occurred_on"])[:10] for r in rows if r["occurred_on"]})
        for day in [*days, *(one_day_before(d) for d in days)]:
            expected = state_as_of(rows, day)
            for attribute in STATE_ATTRIBUTES:
                with self.subTest(day=day, attribute=attribute):
                    found = covering(intervals, attribute, day)
                    self.assertEqual((found.value, found.basis_event) if found else None,
                                     (expected[attribute]["valor"], expected[attribute]["pelo_evento"]) if expected[attribute] else None)

    def test_a_case_with_no_dated_event_has_no_interval(self) -> None:
        self.assertEqual(state_intervals([]), ())


@unittest.skipUnless(DATABASE.is_file(), "banco local ausente")
class RealDatabaseStateIntervalTests(unittest.TestCase):
    """After ``case-timeline-builder build``: what the table says is what ``state_as_of`` says, for every collected case."""

    def test_the_stored_intervals_equal_the_state_as_of_on_every_event_date(self) -> None:
        from case_timeline_builder.storage.extraction_storage import list_events
        connection = open_database(DATABASE)
        self.addCleanup(connection.close)
        checked = 0
        for case_id, number in connection.execute("SELECT case_id, normalized_number FROM cases WHERE is_case_page_collected = 1").fetchall():
            events = list_events(connection, normalized_number=number)
            intervals = [(a, v, f, t) for a, v, f, t in connection.execute(
                "SELECT attribute, value, valid_from, valid_to FROM case_timeline_state_intervals WHERE case_id = ?", (case_id,))]
            days = sorted({str(e["occurred_on"])[:10] for e in events if e["occurred_on"]})
            for day in [*days, *(one_day_before(d) for d in days)]:
                expected = state_as_of(events, day)
                for attribute in STATE_ATTRIBUTES:
                    found = [v for a, v, f, t in intervals if a == attribute and f <= day and (t is None or day < t)]
                    with self.subTest(case=number, day=day, attribute=attribute):
                        self.assertEqual(found[0] if found else None, expected[attribute]["valor"] if expected[attribute] else None)
                    checked += 1
        self.assertGreater(checked, 0)


if __name__ == "__main__":
    unittest.main()
