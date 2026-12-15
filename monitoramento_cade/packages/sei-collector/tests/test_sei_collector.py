import unittest
from datetime import date, timedelta
from urllib.error import HTTPError

from sei_collector.errors import SourceSuspendedError
from support import CASE_NUMBER, PDF_BYTES, WorkspaceTestCase, listing_page

DOCUMENTS_ON_CASE_PAGE = 12
MOVEMENTS_ON_CASE_PAGE = 63


class DiscoverAndCollectTests(WorkspaceTestCase):
    def test_discover_reads_the_case_page_but_downloads_no_documents(self) -> None:
        code, summary = self.cli.invoke("discover", "--type", "summary_merger")

        self.assertEqual((code, summary["status"]), (0, "completed"))
        self.assertEqual((summary["cases_discovered"], summary["case_pages_collected"], summary["documents_downloaded"]), (1, 1, 0))
        with self.database() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM case_protocols").fetchone()[0], DOCUMENTS_ON_CASE_PAGE)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM case_movements").fetchone()[0], MOVEMENTS_ON_CASE_PAGE)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM case_external_accesses").fetchone()[0], 9)
        cache = self.cli.root / "var" / "cache" / "sei"
        self.assertTrue((cache / "search_form.html").is_file())
        self.assertTrue((cache / "cases" / "08700011814202631" / "case_page.html").is_file())

    def test_search_request_carries_the_portal_filter_so_the_server_narrows_results(self) -> None:
        self.cli.invoke("discover", "--type", "summary_merger")
        (post,) = self.portal.search_posts()
        self.assertEqual(post["partialfields"], "id_tipo_proc:100000513 AND sta_prot:P")
        self.assertEqual(post["click"], "1")

    def test_next_pages_are_form_posts_that_repeat_the_filter_and_count_as_submits(self) -> None:
        self.portal.listing_for_type["100000513"] = listing_page(["08700.011814/2026-31"], first=1, total=2, next_inicio=1)
        self.portal.pages_by_inicio["1"] = listing_page(["08700.011901/2026-22"], first=2, total=2, next_inicio=None)

        _, summary = self.cli.invoke("discover", "--type", "summary_merger")
        self.assertEqual((summary["windows_failed"], summary["cases_discovered"]), (0, 2))
        (turn,) = self.portal.page_turns()
        self.assertIn("inicio=1", turn.url)
        self.assertEqual(turn.fields["partialfields"], "id_tipo_proc:100000513 AND sta_prot:P")
        self.assertEqual(turn.fields["click"], "2")

    def test_period_is_split_into_windows_each_with_its_own_date_filter(self) -> None:
        self.cli.invoke("discover", "--type", "summary_merger", "--from", "2026-11-01", "--to", "2026-11-20")
        filters = [post["partialfields"] for post in self.portal.search_posts()]
        self.assertEqual(
            filters,
            [
                "id_tipo_proc:100000513 AND sta_prot:P AND dta_ger:[2026-11-01T00:00:00Z TO 2026-11-13T00:00:00Z]",
                "id_tipo_proc:100000513 AND sta_prot:P AND dta_ger:[2026-11-14T00:00:00Z TO 2026-11-20T00:00:00Z]",
            ],
        )
        self.assertEqual([post["click"] for post in self.portal.search_posts()], ["1", "2"])

    def test_collect_reuses_the_cached_case_page_then_skips_documents_already_stored(self) -> None:
        self.cli.invoke("discover", "--type", "summary_merger")
        case_fetches = len(self.portal.requests_to("processo_exibir"))

        code, first = self.cli.invoke("collect", CASE_NUMBER)
        self.assertEqual((code, first["case_pages_reused"], first["documents_downloaded"]), (0, 1, DOCUMENTS_ON_CASE_PAGE))
        self.assertEqual(len(self.portal.requests_to("processo_exibir")), case_fetches)

        _, second = self.cli.invoke("collect", CASE_NUMBER)
        self.assertEqual((second["documents_downloaded"], second["documents_reused"]), (0, DOCUMENTS_ON_CASE_PAGE))
        stored = list((self.cli.root / "var" / "data" / "sei" / "documents" / "08700011814202631").glob("*.pdf"))
        self.assertEqual(len(stored), DOCUMENTS_ON_CASE_PAGE)

    def test_pending_collect_finishes_known_cases_without_searching_the_portal(self) -> None:
        self.cli.invoke("discover", "--type", "summary_merger")
        posts_before = len(self.portal.search_posts())

        code, summary = self.cli.invoke("collect", "--pending")
        self.assertEqual((code, summary["documents_downloaded"]), (0, DOCUMENTS_ON_CASE_PAGE))
        self.assertEqual(len(self.portal.search_posts()), posts_before)

        _, nothing_left = self.cli.invoke("collect", "--pending")
        self.assertEqual((nothing_left["documents_downloaded"], nothing_left["case_pages_collected"]), (0, 0))

    def test_cache_holds_no_cookies_headers_or_secondary_databases(self) -> None:
        self.cli.invoke("collect", CASE_NUMBER)
        cache = self.cli.root / "var" / "cache"
        self.assertEqual(list(cache.rglob("*.cookies")) + list(cache.rglob("*.sqlite3")) + list(cache.rglob("*.part")), [])
        self.assertTrue((self.cli.root / "var" / "logs" / "sei" / "latest.log").is_symlink())

    def test_progress_is_visible_live_on_stderr_and_in_the_log_while_stdout_stays_json(self) -> None:
        self.cli.invoke("collect", "--type", "summary_merger")
        log_text = (self.cli.root / "var" / "logs" / "sei" / "latest.log").read_text(encoding="utf-8")
        for text in (self.cli.stderr, log_text):
            self.assertIn("[Busca 1/1 | faltam 0]", text)
            self.assertIn("[Processos 1/1 (100.0%)", text)
        self.assertIn("RESUMO DA COLETA", log_text)

    def test_revisit_keeps_both_versions_of_a_changed_document(self) -> None:
        self.cli.invoke("collect", CASE_NUMBER)
        self.portal.document_body = PDF_BYTES + b"\n% revised"
        self.cli.invoke("collect", CASE_NUMBER, "--revisit")
        with self.database() as db:
            versions = db.execute("SELECT COUNT(*) FROM protocol_files WHERE sei_document_id = '1861447'").fetchone()[0]
        self.assertEqual(versions, 2)

    def test_expired_case_link_is_replaced_by_a_fresh_search(self) -> None:
        self.cli.invoke("discover", "--type", "summary_merger")
        with self.database() as db:
            db.execute("UPDATE cases SET public_url = 'https://sei.cade.gov.br/sei/modulos/pesquisa/md_pesq_processo_exibir.php?old'")
            db.commit()
        self.portal.expired_url_marker = "?old"

        code, summary = self.cli.invoke("collect", CASE_NUMBER, "--revisit")
        self.assertEqual((code, summary["status"], summary["case_pages_collected"]), (0, "completed", 1))


class SettledWindowTests(WorkspaceTestCase):
    """A window searched more than search_window_settled_days after its end does not change: a later run reuses what it found."""

    def discover(self, start: date, end: date, *extra: str) -> dict[str, object]:
        _, summary = self.cli.invoke("discover", "--type", "summary_merger", "--from", start.isoformat(), "--to", end.isoformat(), *extra)
        return summary

    def test_an_old_window_is_not_searched_again_by_a_later_run(self) -> None:
        first = self.discover(date(2025, 1, 1), date(2025, 1, 10))
        searches = len(self.portal.search_posts())
        second = self.discover(date(2025, 1, 1), date(2025, 1, 10))
        self.assertEqual(len(self.portal.search_posts()), searches)
        self.assertEqual((second["cases_discovered"], second["windows_succeeded"]), (first["cases_discovered"], 1))
        self.assertNotEqual(second["run_id"], first["run_id"])

    def test_a_recent_window_is_searched_again(self) -> None:
        today = date.today()
        self.discover(today - timedelta(days=5), today)
        searches = len(self.portal.search_posts())
        self.discover(today - timedelta(days=5), today)
        self.assertEqual(len(self.portal.search_posts()), searches + 1)

    def test_revisit_searches_an_old_window_again(self) -> None:
        self.discover(date(2025, 1, 1), date(2025, 1, 10))
        searches = len(self.portal.search_posts())
        self.discover(date(2025, 1, 1), date(2025, 1, 10), "--revisit")
        self.assertEqual(len(self.portal.search_posts()), searches + 1)


class DocumentScopeTests(WorkspaceTestCase):
    OUT_OF_SCOPE = ["Despacho Ordinatório", "Publicação no DOU"]
    OUT_OF_SCOPE_IDS = ("1861830", "1862550")

    def setUp(self) -> None:
        super().setUp()
        self.cli.skip_document_types(self.OUT_OF_SCOPE)

    def document_requests_for(self, document_ids: tuple[str, ...]) -> list[str]:
        downloaded = [self.portal._document_id_by_url.get(r.url) for r in self.portal.requests_to("documento_consulta_externa")]
        return [document_id for document_id in downloaded if document_id in document_ids]

    def test_collect_leaves_skipped_document_types_out_and_reports_them(self) -> None:
        code, summary = self.cli.invoke("collect", CASE_NUMBER)
        self.assertEqual((code, summary["status"]), (0, "completed"))
        self.assertEqual((summary["documents_downloaded"], summary["documents_out_of_scope"]), (DOCUMENTS_ON_CASE_PAGE - 2, 2))
        self.assertEqual(self.document_requests_for(self.OUT_OF_SCOPE_IDS), [])

    def test_all_documents_flag_fetches_the_skipped_types_without_repeating_the_rest(self) -> None:
        self.cli.invoke("collect", CASE_NUMBER)
        _, everything = self.cli.invoke("collect", CASE_NUMBER, "--all-documents")
        self.assertEqual((everything["documents_downloaded"], everything["documents_reused"]), (2, DOCUMENTS_ON_CASE_PAGE - 2))
        self.assertEqual(everything["documents_out_of_scope"], 0)

    def test_pending_ignores_cases_whose_only_missing_documents_are_out_of_scope(self) -> None:
        self.cli.invoke("collect", CASE_NUMBER)
        requests_before = len(self.portal.requests)

        _, nothing_left = self.cli.invoke("collect", "--pending")
        self.assertEqual(len(self.portal.requests), requests_before)
        self.assertEqual(nothing_left["documents_downloaded"], 0)

        _, skipped_now = self.cli.invoke("collect", "--pending", "--all-documents")
        self.assertEqual(skipped_now["documents_downloaded"], 2)

    def test_summary_reports_the_traffic_sent_to_the_portal(self) -> None:
        _, summary = self.cli.invoke("collect", CASE_NUMBER)
        self.assertEqual(set(summary["traffic"]), {"requests_by_kind", "bytes_received", "rests"})
        self.assertIn("Tráfego", self.cli.stderr)


class ResilienceTests(WorkspaceTestCase):
    def test_failed_document_is_logged_and_retried_on_the_next_run_without_redownloading_the_rest(self) -> None:
        self.portal.document_failures["1861448"] = HTTPError("u", 500, "Server error", {}, None)

        code, first = self.cli.invoke("collect", CASE_NUMBER)
        self.assertEqual((code, first["status"]), (0, "completed_with_errors"))
        self.assertEqual((first["documents_downloaded"], first["documents_failed"], first["error_count"]), (11, 1, 1))
        log_text = (self.cli.root / "var" / "logs" / "sei" / "latest.log").read_text(encoding="utf-8")
        self.assertIn("Erros registrados (1):", log_text)
        with self.database() as db:
            self.assertEqual(db.execute("SELECT stage, target FROM collection_errors").fetchall(), [("document", f"{CASE_NUMBER}:1861448")])

        self.portal.document_failures.clear()
        _, second = self.cli.invoke("collect", CASE_NUMBER)
        self.assertEqual((second["status"], second["documents_downloaded"], second["documents_reused"]), ("completed", 1, 11))

    def test_unparseable_case_page_is_cached_for_diagnosis_and_does_not_stop_the_run(self) -> None:
        self.portal.listing_for_type["100000513"] = listing_page(
            [CASE_NUMBER, "08700.011900/2026-11"], first=1, total=2, next_inicio=None,
        )
        original_case = self.portal._case_page
        self.portal._case_page = original_case.replace("(63 registros)", "(64 registros)")

        code, summary = self.cli.invoke("discover", "--type", "summary_merger")
        self.assertEqual((code, summary["status"], summary["case_pages_failed"]), (0, "completed_with_errors", 2))
        failed = list((self.cli.root / "var" / "cache" / "sei" / "failed_pages").glob("*.html"))
        self.assertEqual(len(failed), 2)

    def test_source_suspension_stops_requests_and_still_writes_the_summary(self) -> None:
        self.portal.raise_on_case_page = SourceSuspendedError("Desafio de acesso")

        code, summary = self.cli.invoke("collect", "--type", "summary_merger")
        self.assertEqual((code, summary["status"]), (1, "paused_by_source"))
        self.assertIn("paused_by_source", (self.cli.root / "var" / "logs" / "sei" / "latest.log").read_text(encoding="utf-8"))

        self.portal.raise_on_case_page = None
        code, resumed = self.cli.invoke("collect", "--type", "summary_merger")
        self.assertEqual((code, resumed["status"]), (0, "completed"))

    def test_interrupted_pagination_resumes_from_the_checkpoint(self) -> None:
        numbers_page_1 = ["08700.011814/2026-31", "08700.011901/2026-22"]
        numbers_page_2 = ["08700.011902/2026-33"]
        self.portal.listing_for_type["100000513"] = listing_page(numbers_page_1, first=1, total=3, next_inicio=2)
        self.portal.pages_by_inicio["2"] = listing_page(numbers_page_2, first=3, total=3, next_inicio=None)
        self.portal.page_failures["2"] = HTTPError("u", 500, "Page 2 down", {}, None)

        _, first = self.cli.invoke("discover", "--type", "summary_merger")
        self.assertEqual((first["windows_failed"], first["status"]), (1, "completed_with_errors"))
        with self.database() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM cases").fetchone()[0], 2)

        self.portal.page_failures.clear()
        searches_before = len(self.portal.search_posts())
        _, second = self.cli.invoke("discover", "--type", "summary_merger")
        self.assertEqual((second["windows_failed"], second["total_cases_in_db"]), (0, 3))
        self.assertEqual(len(self.portal.search_posts()), searches_before)  # resumed at the checkpointed page, not from page 1
        resumed_turn = self.portal.page_turns()[-1]
        self.assertIn("id_tipo_proc:100000513", resumed_turn.fields["partialfields"])

    def test_repeated_result_page_is_detected_as_a_pagination_loop(self) -> None:
        loop = listing_page(["08700.011814/2026-31"], first=1, total=2, next_inicio=1)
        self.portal.listing_for_type["100000513"] = loop
        self.portal.pages_by_inicio["1"] = loop

        _, summary = self.cli.invoke("discover", "--type", "summary_merger")
        self.assertEqual(summary["windows_failed"], 1)


class QueryTests(WorkspaceTestCase):
    def test_cases_command_filters_stored_cases_by_interested_party_and_prints_the_timeline(self) -> None:
        import io
        import json
        from contextlib import redirect_stdout

        from sei_collector.cli import main

        self.cli.invoke("discover", "--type", "summary_merger")
        with redirect_stdout(io.StringIO()) as out:
            main(["cases", "--interested", "Mitsubishi", "--config", str(self.cli.config)])
            matching = [json.loads(line) for line in out.getvalue().splitlines()]
        with redirect_stdout(io.StringIO()) as out:
            main(["cases", "--interested", "Ninguem", "--config", str(self.cli.config)])
            none = out.getvalue()
        self.assertEqual(len(matching), 1)
        self.assertEqual(len(matching[0]["andamentos"]), MOVEMENTS_ON_CASE_PAGE)
        self.assertEqual(matching[0]["andamentos"][0]["data_hora"], "2026-12-08T11:35:00")
        self.assertEqual(none, "")


if __name__ == "__main__":
    unittest.main()
