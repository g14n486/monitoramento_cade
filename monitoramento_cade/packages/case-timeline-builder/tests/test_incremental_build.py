"""Incremental build: a case whose inputs did not change since its last build is not analyzed again."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from cade_case_store.case_repository import CaseRepository
from cade_case_store.database import initialize_schema, open_database
from cade_case_store.models import DiscoveredCase
from run_toolkit.code_version import CodeVersion
from case_timeline_builder import pipeline
from case_timeline_builder.build_inputs import valid_until
from case_timeline_builder.dictionary_suggestions import last_build
from case_timeline_builder.domain.dictionaries import Dictionaries
from case_timeline_builder.extraction.text_store import TextStore
from case_timeline_builder.testing import synthetic_case

CLEAN = CodeVersion("abc123", False)
NO_DICTIONARIES = Dictionaries()
CASE = synthetic_case(titles=(("Procuração", "2026-05-01"),), sha256="aaa")


class IncrementalBuildTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.connection = open_database(self.root / "cade.sqlite3")
        self.addCleanup(self.connection.close)
        initialize_schema(self.connection)
        CaseRepository(self.connection).upsert_discovered_cases([DiscoveredCase(CASE.normalized_number, CASE.formatted_number, "")])

    def build(self, case=CASE, dictionaries=NO_DICTIONARIES, code=CLEAN, **options):
        with mock.patch.object(pipeline.CaseRepository, "query_cases", return_value=[case]), \
                mock.patch.object(pipeline, "current_code_version", return_value=code):
            return pipeline.build_case_timelines(self.connection, dictionaries, self.root, TextStore(self.root / "textos"), **options)

    def test_a_case_with_the_same_inputs_is_not_analyzed_again(self) -> None:
        self.assertEqual(self.build().cases_built, 1)
        second = self.build()
        self.assertEqual((second.cases_built, second.cases_unchanged), (0, 1))

    def test_a_changed_document_rebuilds_the_case(self) -> None:
        self.build()
        changed = synthetic_case(titles=(("Procuração", "2026-05-01"),), sha256="bbb")
        self.assertEqual(self.build(changed).cases_built, 1)

    def test_a_changed_dictionary_rebuilds_the_case(self) -> None:
        self.build()
        self.assertEqual(self.build(dictionaries=Dictionaries(fingerprint="outro")).cases_built, 1)

    def test_new_code_or_uncommitted_changes_rebuild_every_case(self) -> None:
        self.build()
        self.assertEqual(self.build(code=CodeVersion("def456", False)).cases_built, 1)
        self.build(code=CodeVersion("def456", True))
        self.assertEqual(self.build(code=CodeVersion("def456", True)).cases_built, 1)

    def test_full_rebuilds_even_an_unchanged_case(self) -> None:
        self.build()
        self.assertEqual(self.build(full=True).cases_built, 1)

    def test_a_case_whose_state_changes_on_a_later_date_is_rebuilt_on_that_date(self) -> None:
        self.build(as_of="2026-06-01")
        with mock.patch.object(pipeline, "valid_until", return_value="2026-07-01"):
            self.build(as_of="2026-06-01", full=True)
        self.assertEqual(self.build(as_of="2026-06-30").cases_built, 0)
        self.assertEqual(self.build(as_of="2026-07-01").cases_built, 1)

    def test_the_case_rows_are_the_same_whether_rebuilt_or_skipped(self) -> None:
        self.build()
        before = self.connection.execute("SELECT count(*) FROM case_timeline_entries").fetchone()
        self.build()
        self.assertEqual(self.connection.execute("SELECT count(*) FROM case_timeline_entries").fetchone(), before)

    def test_the_dictionary_impact_reads_what_a_current_build_found_instead_of_analyzing_again(self) -> None:
        self.build()
        with mock.patch.object(last_build, "current_code_version", return_value=CLEAN):
            places, reused = last_build.found_by_last_build(self.connection, NO_DICTIONARIES, otherwise=self.fail)
            places(CASE)
        self.assertEqual(reused, [CASE.case_id])

    def test_a_case_built_with_another_dictionary_is_analyzed_for_the_impact(self) -> None:
        self.build()
        with mock.patch.object(last_build, "current_code_version", return_value=CLEAN):
            places, reused = last_build.found_by_last_build(self.connection, Dictionaries(fingerprint="outro"), otherwise=lambda case: {("x", "y", 1)})
            self.assertEqual(places(CASE), {("x", "y", 1)})
        self.assertEqual(reused, [])


class ValidUntilTests(unittest.TestCase):
    def test_the_state_is_valid_until_the_first_dated_fact_after_the_day_it_was_computed(self) -> None:
        events = [{"occurred_on": "2026-05-01"}, {"occurred_on": "2026-09-01"}, {"occurred_on": "2026-07-15T10:00"}]
        self.assertEqual(valid_until(events, "2026-06-01"), "2026-07-15")
        self.assertEqual(valid_until(events, "2026-10-01"), "")


if __name__ == "__main__":
    unittest.main()
