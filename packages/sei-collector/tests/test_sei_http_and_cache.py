import tempfile
import unittest
from contextlib import closing
from http.client import HTTPResponse
from io import BufferedReader, BytesIO
from pathlib import Path
from time import monotonic
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.request import Request as UrllibRequest

from sei_collector.settings import SeiSourceConfig, SessionBudget
from cade_case_store.database import initialize_schema, open_database
from sei_collector.errors import SourceCooldownError, SourceSuspendedError
from sei_collector.portal.http_models import HttpRequest, HttpResponse
from cade_case_store.run_repository import RunRepository
from sei_collector.collection.document_storage import SeiDocumentStore
from sei_collector.portal.http_client import CHALLENGE_BLOCK_PAGE, SeiHttpClient, classify_access_challenge
from sei_collector.portal.page_cache import SeiPageCache

from support import fixture_bytes

URL = "https://sei.cade.gov.br/publico"


def _test_sei_config() -> SeiSourceConfig:
    return SeiSourceConfig(
        base_url="https://sei.cade.gov.br",
        search_path="/sei/modulos/pesquisa/md_pesq_processo_pesquisar.php",
        allowed_hosts=("sei.cade.gov.br",),
        min_interval_seconds=0.0,
        connect_timeout_seconds=5.0,
        read_timeout_seconds=10.0,
        max_attempts=2,
        retry_budget_seconds=10.0,
        default_retry_after_seconds=60,
        max_download_mib=10,
        search_params={"acao_externa": "protocolo_pesquisar"},
        case_types={"ordinary_merger": "100000512"},
        headers={"User-Agent": "SeiCollector/0.1"},
        session_budget=SessionBudget(max_requests=100, max_mib=100, rest_minutes=30),
    )


class AccessChallengeDetectionTests(unittest.TestCase):
    def test_real_portal_pages_are_not_challenges_even_though_they_embed_captcha_markup(self) -> None:
        for name in ("search_form.html", "search_results.html", "case_page.html"):
            with self.subTest(page=name):
                page = HttpResponse(URL, fixture_bytes(name), "text/html", "iso-8859-1")
                self.assertIsNone(classify_access_challenge(page))

    def test_bare_captcha_page_and_block_titles_are_challenges(self) -> None:
        for body in (b'<form><input id="txtCaptcha"></form>', b"<title>Acesso Negado</title>"):
            with self.subTest(body=body):
                self.assertIsNotNone(classify_access_challenge(HttpResponse(URL, body, "text/html")))

    def test_cade_network_filter_page_is_a_block(self) -> None:
        page = HttpResponse(URL, fixture_bytes("block_page.html"), "text/html")
        self.assertEqual(classify_access_challenge(page), CHALLENGE_BLOCK_PAGE)


class SeiHttpAndCacheTests(unittest.TestCase):
    def test_every_distinct_case_page_is_kept_by_hash_with_its_capture_log(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp)
            cache = SeiPageCache(cache_dir)
            first = cache.save_case_page("08700001234202612", b"<html>Sumario</html>")
            cache.save_case_page("08700001234202612", b"<html>Sumario</html>")
            second = cache.save_case_page("08700001234202612", b"<html>Ordinario</html>")

            history = cache_dir / "sei" / "cases" / "08700001234202612" / "historico"
            self.assertEqual((history / f"{first.sha256}.html").read_bytes(), b"<html>Sumario</html>")
            self.assertEqual((history / f"{second.sha256}.html").read_bytes(), b"<html>Ordinario</html>")
            self.assertEqual(len(list(history.glob("*.html"))), 2)
            log_lines = (history / "capturas.tsv").read_text(encoding="utf-8").splitlines()
            self.assertEqual([line.split("\t")[1] for line in log_lines[1:]], [first.sha256, second.sha256])
            self.assertEqual(log_lines[0], "capturado_em\tsha256")
            self.assertEqual(cache.case_page_history("08700001234202612"), [
                (log_lines[1].split("\t")[0], first.sha256), (log_lines[2].split("\t")[0], second.sha256)])
            self.assertEqual(cache.load_fresh_case_page("08700001234202612", max_age_seconds=3600), b"<html>Ordinario</html>")

    def test_page_cache_stores_only_useful_html_with_zero_cookie_or_header_bloat(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            cache_dir = Path(directory) / "cache"
            cache = SeiPageCache(cache_dir)
            cache.save_search_form(b"<form>search</form>")
            self.assertTrue((cache_dir / "sei" / "search_form.html").is_file())

            saved = cache.save_case_page("08700001234202612", b"<html>case</html>")
            self.assertEqual(saved.relative_path, "sei/cases/08700001234202612/case_page.html")
            self.assertEqual(cache.load_fresh_case_page("08700001234202612", max_age_seconds=3600), b"<html>case</html>")
            self.assertIsNone(cache.load_fresh_case_page("08700001234202612", max_age_seconds=0))

            failed_rel = cache.save_failed_page("window_100", b"<html>broken</html>")
            self.assertTrue((cache_dir / failed_rel).is_file())
            self.assertEqual(list(cache_dir.rglob("*.cookies")), [])
            self.assertEqual(list(cache_dir.rglob("*.headers")), [])

    def test_document_store_saves_atomically_under_sei_documents(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory) / "data"
            store = SeiDocumentStore(data_dir)
            stored = store.save_document("08700001234202612", "123", HttpResponse(URL, b"%PDF-1.4\nbody", "application/pdf"), "pdf")
            self.assertTrue((data_dir / stored.relative_path).is_file())
            self.assertIn("sei/documents/08700001234202612/123_", stored.relative_path)
            self.assertTrue(stored.relative_path.endswith(".pdf"))

    def test_http_client_keeps_cookies_in_memory_and_enforces_cooldown_and_suspension(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with closing(open_database(root / "cade.sqlite3")) as conn:
                initialize_schema(conn)
                run_repo = RunRepository(conn)
                cfg = _test_sei_config()
                client = SeiHttpClient(cfg, run_repo, root / "cache")

                # Verify HTTP 200 CAPTCHA suspends source immediately
                captcha = HttpResponse(URL, b'<input name="txtCaptcha">', "text/html")
                with patch.object(client, "_download", return_value=captcha), self.assertRaises(SourceSuspendedError):
                    client.fetch(HttpRequest(URL))
                (saved,) = (root / "cache" / "sei" / "challenges").glob("*_captcha.html")
                self.assertEqual(saved.read_bytes(), b'<input name="txtCaptcha">')
                self.assertIn(str(saved), run_repo.get_source_control("sei").suspended_reason)
                with patch.object(client, "_download") as dl, self.assertRaises(SourceSuspendedError):
                    client.fetch(HttpRequest(URL))
                dl.assert_not_called()

                run_repo.resume_source("sei")

                # Verify 429 Retry-After persists cooldown across instances
                err = HTTPError(URL, 429, "Too Many", {"Retry-After": "3600"}, None)
                with patch.object(client, "_download", side_effect=err), self.assertRaises(SourceCooldownError):
                    client.fetch(HttpRequest(URL))
                second_client = SeiHttpClient(cfg, run_repo, root / "cache")
                with patch.object(second_client, "_download") as dl2, self.assertRaises(SourceCooldownError):
                    second_client.fetch(HttpRequest(URL))
                dl2.assert_not_called()

                # Zero cookie files anywhere on disk
                self.assertEqual(list(root.rglob("*.cookies")), [])

    def test_http_client_counts_every_request_by_kind_and_names_the_session_in_a_challenge(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with closing(open_database(root / "cade.sqlite3")) as conn:
                initialize_schema(conn)
                run_repo = RunRepository(conn)
                client = SeiHttpClient(_test_sei_config(), run_repo, root / "cache")
                document_url = "https://sei.cade.gov.br/sei/modulos/pesquisa/md_pesq_documento_consulta_externa.php?t"
                pdf = HttpResponse(document_url, b"%PDF-1.7 body", "application/pdf")
                with patch.object(client, "_download", return_value=pdf):
                    client.fetch(HttpRequest(document_url))
                    client.fetch(HttpRequest(document_url))
                failure = HTTPError(document_url, 500, "Server error", {}, None)
                with patch.object(client, "_download", side_effect=[failure, pdf]):
                    client.fetch(HttpRequest(document_url))

                totals = client.traffic.run_totals()
                self.assertEqual(totals.requests_by_kind, {"peca": 4})
                self.assertEqual(totals.bytes_received, 3 * len(b"%PDF-1.7 body"))

                captcha = HttpResponse(document_url, b'<input name="txtCaptcha">', "text/html")
                with patch.object(client, "_download", return_value=captcha), self.assertRaises(SourceSuspendedError) as raised:
                    client.fetch(HttpRequest(document_url))
                self.assertIn("5 requisições", str(raised.exception))
                self.assertIn("5 requisições", run_repo.get_source_control("sei").suspended_reason)

    def test_block_page_suspension_names_the_transaction_for_the_support_desk(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with closing(open_database(root / "cade.sqlite3")) as conn:
                initialize_schema(conn)
                run_repo = RunRepository(conn)
                client = SeiHttpClient(_test_sei_config(), run_repo, root / "cache")
                block = HttpResponse(URL, fixture_bytes("block_page.html"), "text/html")
                with patch.object(client, "_download", return_value=block), self.assertRaises(SourceSuspendedError) as raised:
                    client.fetch(HttpRequest(URL))
                for text in (str(raised.exception), run_repo.get_source_control("sei").suspended_reason):
                    self.assertIn("ID da transação 14293203277604724807", text)
                    self.assertIn("suporte@cade.gov.br", text)
                (saved,) = (root / "cache" / "sei" / "challenges").glob("*_bloqueio.html")
                self.assertEqual(saved.read_bytes(), fixture_bytes("block_page.html"))

    def test_suspended_source_is_refused_before_any_rest(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with closing(open_database(root / "cade.sqlite3")) as conn:
                initialize_schema(conn)
                run_repo = RunRepository(conn)
                client = SeiHttpClient(_test_sei_config(), run_repo, root / "cache")
                run_repo.suspend_source("sei", "sei.cade.gov.br", "Desafio de acesso")
                with patch.object(client.traffic, "rest_if_session_spent") as rest, self.assertRaises(SourceSuspendedError):
                    client.fetch(HttpRequest(URL))
                rest.assert_not_called()

    def test_streamed_download_discards_part_file_on_truncated_transfer(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with closing(open_database(root / "cade.sqlite3")) as conn:
                initialize_schema(conn)
                client = SeiHttpClient(_test_sei_config(), RunRepository(conn), root / "cache")

                body = b"%PDF-" + b"x" * 2048
                headers = f"HTTP/1.1 200 OK\r\nContent-Type: application/pdf\r\nContent-Length: {len(body) + 10}\r\n\r\n"
                raw = BytesIO(headers.encode() + body)
                raw._sock = Mock()
                stream = HTTPResponse(Mock(makefile=Mock(return_value=BufferedReader(raw))))
                stream.begin()
                stream.url = URL
                with patch.object(client._opener, "open", return_value=stream):
                    with self.assertRaises(ConnectionError):
                        client._download(UrllibRequest(URL), monotonic() + 2)
                self.assertEqual(list((root / "cache").rglob("*.part")), [])
