"""The chronology the builder gives for the processes that were really collected (skipped where they are not).

These are the facts read by eye from the documents; if a refactor changes one, this fails. They run against the
local database after ``case-timeline-builder build`` and are not part of the portable suite.
"""

import unittest
from pathlib import Path

from cade_case_store.database import open_database
from cade_case_store.identifiers import normalize_process_number
from case_timeline_builder.events.state_as_of import state_as_of
from case_timeline_builder.storage.extraction_storage import list_events

ROOT = Path(__file__).resolve().parents[3]
DATABASE = ROOT / "var" / "data" / "cade.sqlite3"

# (process, day, attribute, expected value, expected since)
EXPECTED_STATES = (
    ("08700.009531/2022-04", "2022-12-31", "classe", "PP", None),
    ("08700.009531/2022-04", "2023-06-01", "classe", "IA", None),
    ("08700.009531/2022-04", "2025-01-01", "classe", "PA", None),
    ("08700.004588/2020-47", "2026-12-01", "classe", "IA", "2021-03-10"),
    ("08700.000726/2021-08", "2026-12-01", "rito", "ordinario", None),
    ("08700.000726/2021-08", "2021-07-22", "complexidade", None, None),
    ("08700.000726/2021-08", "2021-07-23", "complexidade", "sim", "2021-07-23"),
    ("08700.005422/2019-12", "2026-12-01", "rito", "sumario", None),
    ("08700.003048/2021-27", "2026-12-01", "fase", "encerrada", "2022-03-24"),
    ("08700.003978/2026-95", "2026-12-01", "complexidade", "sim", "2026-10-15"),
)


@unittest.skipUnless(DATABASE.is_file(), "banco local ausente")
class RealCaseChronologyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.connection = open_database(DATABASE)
        cls.addClassCleanup(cls.connection.close)

    def state(self, process: str, day: str) -> dict[str, object]:
        events = list_events(self.connection, normalized_number=normalize_process_number(process))
        if not events:
            self.skipTest(f"{process} não coletado ou sem build")
        return state_as_of(events, day)

    def test_the_chronology_matches_what_was_read_from_the_documents(self) -> None:
        for process, day, attribute, value, since in EXPECTED_STATES:
            with self.subTest(process=process, day=day, attribute=attribute):
                found = self.state(process, day)[attribute]
                self.assertEqual(found["valor"] if found else None, value)
                if since:
                    self.assertEqual(str(found["desde"])[:10], since)

    def test_no_collected_case_changed_from_sumario_to_ordinario(self) -> None:
        for process in sorted({p for p, *_ in EXPECTED_STATES}):
            with self.subTest(process=process):
                events = list_events(self.connection, normalized_number=normalize_process_number(process), event_type="rito_convertido")
                self.assertEqual(events, [])


if __name__ == "__main__":
    unittest.main()
