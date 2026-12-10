import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from cade_case_store.case_queries import list_pending_cases
from cade_case_store.case_repository import CaseRepository
from cade_case_store.database import initialize_schema, open_database
from cade_case_store.models import DiscoveredCase
from sei_collector.portal.case_page_parser import parse_case_page
from support import CASE_NORMALIZED, CASE_NUMBER, ISO_8859_1, fixture_bytes

CASE_URL = "https://sei.cade.gov.br/sei/modulos/pesquisa/md_pesq_processo_exibir.php?token"


class CaseRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.connection = open_database(Path(self._directory.name) / "cade.sqlite3")
        self.addCleanup(self.connection.close)
        initialize_schema(self.connection)
        self.repo = CaseRepository(self.connection)
        self.parsed = parse_case_page(CASE_URL, fixture_bytes("case_page.html"), CASE_NORMALIZED, ISO_8859_1)

    def save(self, parsed=None) -> int:
        return self.repo.save_case_page(parsed or self.parsed, "sha", "sei/cases/x/case_page.html", 1.0)

    def test_saved_case_round_trips_with_protocols_movements_parties_and_accesses(self) -> None:
        self.save()
        case = self.repo.get_case(CASE_NORMALIZED)
        self.assertEqual(case.formatted_number, CASE_NUMBER)
        self.assertEqual(case.registration_date, "2026-12-04")
        self.assertEqual(len(case.interested_parties), 2)
        self.assertEqual((len(case.protocols), len(case.movements)), (12, 63))
        self.assertEqual(len(case.external_accesses), 9)
        self.assertEqual([r.relation_type for r in case.related_cases], ["restricted_appendix"])
        self.assertEqual(case.movements[0].occurred_at, "2026-12-08T11:35:00")

    def test_refresh_keeps_first_seen_dates_and_downloaded_files(self) -> None:
        self.save()
        self.repo.record_protocol_file(CASE_NORMALIZED, "1861447", "abc", "pdf", 10, "sei/documents/x.pdf", "https://x")
        before = self.repo.get_case(CASE_NORMALIZED)
        self.connection.execute("UPDATE case_movements SET first_seen_at = '2020-01-01'")
        self.connection.execute("UPDATE case_protocols SET first_seen_at = '2020-01-01'")

        self.save()
        after = self.repo.get_case(CASE_NORMALIZED)
        self.assertEqual({m.first_seen_at for m in after.movements}, {"2020-01-01"})
        self.assertEqual({p.first_seen_at for p in after.protocols}, {"2020-01-01"})
        self.assertEqual(len(after.protocols), len(before.protocols))
        kept = next(p for p in after.protocols if p.sei_document_id == "1861447")
        self.assertEqual((kept.current_file_sha256, kept.current_file_path), ("abc", "sei/documents/x.pdf"))

    def test_new_movement_on_refresh_is_inserted_with_its_own_first_seen_date(self) -> None:
        self.save()
        self.connection.execute("UPDATE case_movements SET first_seen_at = '2020-01-01'")
        newest = replace(self.parsed.movements[0], sei_movement_id="99999999", movement_order=0, description="Novo andamento")
        shifted = tuple(replace(m, movement_order=m.movement_order + 1) for m in self.parsed.movements)
        self.save(replace(self.parsed, movements=(newest, *shifted)))

        movements = self.repo.get_case(CASE_NORMALIZED).movements
        self.assertEqual(len(movements), 64)
        self.assertNotEqual(movements[0].first_seen_at, "2020-01-01")
        self.assertEqual(movements[1].first_seen_at, "2020-01-01")

    def test_cancelled_documents_are_flagged_and_skipped_by_the_pending_queue(self) -> None:
        cancelled = tuple(
            replace(p, is_cancelled=True) if p.sei_document_id == "1861447" else p for p in self.parsed.protocols
        )
        self.save(replace(self.parsed, protocols=cancelled))
        protocols = {p.sei_document_id: p for p in self.repo.get_case(CASE_NORMALIZED).protocols}
        self.assertTrue(protocols["1861447"].is_cancelled)
        self.assertFalse(protocols["1861448"].is_cancelled)
        for protocol in protocols.values():
            if not protocol.is_cancelled:
                self.repo.record_protocol_file(CASE_NORMALIZED, protocol.sei_document_id, "h", "pdf", 1, "p", "u")
        self.assertEqual(list_pending_cases(self.connection, download_documents=True), [])

    def test_discovery_does_not_overwrite_data_read_from_the_case_page(self) -> None:
        self.save()
        self.repo.upsert_discovered_cases([DiscoveredCase(CASE_NORMALIZED, CASE_NUMBER, "https://new", sei_type_label="Outro", unit="SG")])
        case = self.repo.get_case(CASE_NORMALIZED)
        self.assertEqual(case.sei_type_label, "Finalístico: Ato de Concentração Sumário")
        self.assertEqual((case.public_url, case.unit), ("https://new", "SG"))

    def test_linked_processes_with_public_links_become_discoverable(self) -> None:
        related = replace(self.parsed.related_cases[0], public_url="https://sei.cade.gov.br/linked")
        self.save(replace(self.parsed, related_cases=(related,)))
        self.assertIsNotNone(self.repo.get_case(related.normalized_number))


if __name__ == "__main__":
    unittest.main()
