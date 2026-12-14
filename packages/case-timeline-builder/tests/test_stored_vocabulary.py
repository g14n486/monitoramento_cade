"""The values the builder stores are Portuguese, and one fact has one word wherever it is stored (docs/vocabulario.md)."""

import sqlite3
import unittest

from case_timeline_builder.domain.timeline_entry import FILLED, TO_FILL
from case_timeline_builder.domain.trigger import TriggerStatus
from case_timeline_builder.entries.entry_builder import build_timeline_entries
from case_timeline_builder.events.title_events import events_from_records
from case_timeline_builder.storage.timeline_tables import TIMELINE_SCHEMA_VERSION, ensure_timeline_tables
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


class Version16MigrationTests(unittest.TestCase):
    def test_a_version_15_base_drops_the_rows_with_english_values_and_builds_every_case_again(self) -> None:
        connection = sqlite3.connect(":memory:")
        connection.execute("CREATE TABLE cases (case_id INTEGER PRIMARY KEY, formatted_number TEXT, normalized_number TEXT)")
        connection.execute("INSERT INTO cases VALUES (1, 'x', 'y')")
        ensure_timeline_tables(connection)
        connection.execute("DROP TABLE case_timeline_entries")
        connection.execute("CREATE TABLE case_timeline_entries (case_id INTEGER, status TEXT CHECK (status IN ('filled', 'to_fill')))")
        connection.execute("INSERT INTO case_timeline_case_inputs VALUES (1, 'b', 'h', '')")
        connection.execute("UPDATE case_timeline_meta SET value = '15' WHERE key = 'schema_version'")
        ensure_timeline_tables(connection)
        ddl = connection.execute("SELECT sql FROM sqlite_master WHERE name = 'case_timeline_entries'").fetchone()[0]
        self.assertIn("'a_preencher'", ddl)
        self.assertEqual(connection.execute("SELECT COUNT(*) FROM case_timeline_case_inputs").fetchone()[0], 0)
        self.assertEqual(connection.execute("SELECT value FROM case_timeline_meta WHERE key = 'schema_version'").fetchone()[0],
                         str(TIMELINE_SCHEMA_VERSION))
