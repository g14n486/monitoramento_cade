"""The values the builder stores are Portuguese, and one fact has one word wherever it is stored (docs/vocabulario.md)."""

import unittest

from case_timeline_builder.domain.timeline_entry import FILLED, TO_FILL
from case_timeline_builder.domain.trigger import TriggerStatus
from case_timeline_builder.entries.entry_builder import build_timeline_entries
from case_timeline_builder.events.title_events import events_from_records
from case_timeline_fixtures import synthetic_case


class StoredWordsTests(unittest.TestCase):
    def test_statuses_are_portuguese(self) -> None:
        self.assertEqual([s.value for s in TriggerStatus], ["observado", "hipotese", "suspenso"])
        self.assertEqual((FILLED, TO_FILL), ("preenchido", "a_preencher"))

    def test_an_entry_and_an_event_from_the_same_title_say_the_same_source(self) -> None:
        case = synthetic_case(titles=(("Despacho SG 840", "2026-05-02"), ("Certidão de Trânsito em Julgado", "2026-05-03")))
        entry_sources = {e.source_kind for e in build_timeline_entries(case).entries if e.source_ref.startswith("protocol:")}
        event_sources = {e.source_kind for e in events_from_records(case) if e.source_ref.startswith("protocol:")}
        self.assertEqual(entry_sources, {"titulo_do_documento"})
        self.assertEqual(event_sources, entry_sources)

    def test_the_cadastral_type_is_the_same_source_in_entries_and_events(self) -> None:
        case = synthetic_case()
        entry_sources = {e.source_kind for e in build_timeline_entries(case).entries if e.variable == "classe_processual"}
        event_sources = {e.source_kind for e in events_from_records(case) if e.event_type == "tipo_cadastral_na_coleta"}
        self.assertEqual((entry_sources, event_sources), ({"tipo_cadastral"}, {"tipo_cadastral"}))

