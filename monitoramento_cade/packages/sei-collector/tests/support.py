"""Shared test helpers: real SEI fixtures and a fake portal that serves them.

Fixtures under ``fixtures/sei`` are trimmed copies of real public pages (ISO-8859-1,
lawyer names/e-mails anonymized). The results listing keeps 3 of its records and its
counter was adjusted to ``Exibindo 1 - 3 de 5`` so that it stays self-consistent.
"""

import io
import json
import re
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from sei_collector.portal.http_models import HttpRequest, HttpResponse
from sei_collector.portal.case_page_parser import parse_case_page
from sei_collector.cli import main
from sei_collector.portal.search_parser import parse_search_results_page

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "sei"
CONFIG_TEMPLATE = Path(__file__).resolve().parents[3] / "config.toml"
CASE_NUMBER = "08700.011814/2026-31"
CASE_NORMALIZED = "08700011814202631"
SUMMARY_MERGER_CODE = "100000513"
PDF_BYTES = b"%PDF-1.7\n%real-enough\n%%EOF"
ISO_8859_1 = "iso-8859-1"
CASE_PAGE_URL = "https://sei.cade.gov.br/sei/modulos/pesquisa/md_pesq_processo_exibir.php?x"


def fixture_bytes(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def html_response(url: str, body: bytes) -> HttpResponse:
    return HttpResponse(url, body, "text/html", ISO_8859_1)


def single_result_listing() -> bytes:
    """The results fixture reduced to its first record (CASE_NUMBER) and no next page."""
    text = fixture_bytes("search_results.html").decode(ISO_8859_1)
    records = text.split('<tr class="pesquisaTituloRegistro">')
    kept = records[0] + '<tr class="pesquisaTituloRegistro">' + records[1].split("</table>")[0] + "</table>"
    kept = re.sub(r"Exibindo 1 - 3 de 5", "1 resultado", kept)
    return (kept + "</body></html>").encode(ISO_8859_1)


NO_RESULTS_LISTING = b'<html><body><div class="sem-resultado">Nenhum resultado</div></body></html>'


def listing_page(numbers: list[str], *, first: int, total: int, next_inicio: int | None) -> bytes:
    """A results page built from the fixture's record markup, one record per number."""
    text = fixture_bytes("search_results.html").decode(ISO_8859_1)
    head, _, rest = text.partition('<tr class="pesquisaTituloRegistro">')
    template = '<tr class="pesquisaTituloRegistro">' + rest.split('<tr class="pesquisaTituloRegistro">')[0]
    template = template.split("</table>")[0]
    records = "".join(
        template.replace(CASE_NUMBER, number).replace("id_orgao_acesso_externo=0", f"id_orgao_acesso_externo=0&n={number}")
        for number in numbers
    )
    head = head.replace("Exibindo 1 - 3 de 5", f"Exibindo {first} - {first + len(numbers) - 1} de {total}")
    nav = ""
    if next_inicio is not None:
        nav = (
            "<a href=\"javascript:pagina.ir('md_pesq_processo_pesquisar.php?acao_externa=protocolo_pesquisar"
            f"&acao_origem_externa=protocolo_pesquisar_paginado&inicio={next_inicio}&id_orgao_acesso_externo=0')\">Próxima</a>"
        )
    return (head + records + "</table>" + nav + "</body></html>").encode(ISO_8859_1)


class FakeSeiPortal:
    """Serves the fixtures; failures and alternative bodies are injected per test."""

    def __init__(self) -> None:
        self.requests: list[HttpRequest] = []
        self.listing_for_type: dict[str, bytes] = {SUMMARY_MERGER_CODE: single_result_listing()}
        self.pages_by_inicio: dict[str, bytes] = {}
        self.page_failures: dict[str, Exception] = {}
        self.document_failures: dict[str, Exception] = {}
        self.document_body = PDF_BYTES
        self.expired_url_marker = ""
        self.raise_on_case_page: Exception | None = None
        self._case_page = fixture_bytes("case_page.html").decode(ISO_8859_1)
        self._number_by_case_url: dict[str, str] = {}
        self._document_id_by_url = {
            p.public_url: p.sei_document_id
            for p in parse_case_page(CASE_PAGE_URL, self._case_page.encode(ISO_8859_1), CASE_NORMALIZED, ISO_8859_1).protocols
        }

    def fetch(self, request: HttpRequest) -> HttpResponse:
        self.requests.append(request)
        if "md_pesq_processo_pesquisar.php" in request.url:
            return self._search(request)
        if "md_pesq_processo_exibir.php" in request.url:
            return self._case(request)
        if "md_pesq_documento_consulta_externa.php" in request.url:
            return self._document(request)
        raise AssertionError(f"Unexpected URL: {request.url}")

    def requests_to(self, fragment: str) -> list[HttpRequest]:
        return [r for r in self.requests if fragment in r.url]

    def search_posts(self) -> list[dict[str, str]]:
        """Form fields of every search POST that starts a window (not the page-turning ones)."""
        return [r.fields for r in self.requests if r.fields is not None and "inicio=" not in r.url]

    def page_turns(self) -> list[HttpRequest]:
        return [r for r in self.requests if r.fields is not None and "inicio=" in r.url]

    def _search(self, request: HttpRequest) -> HttpResponse:
        if request.fields is None:
            return html_response(request.url, fixture_bytes("search_form.html"))
        if "inicio=" in request.url:
            return self._next_page(request)
        if request.fields.get("txtProtocoloPesquisa"):
            return self._listing(request.url, single_result_listing())
        listing = self.listing_for_type.get(request.fields["selTipoProcedimentoPesquisa"], NO_RESULTS_LISTING)
        return self._listing(request.url, listing)

    def _next_page(self, request: HttpRequest) -> HttpResponse:
        """Like the real portal, a page only makes sense together with the filter it was searched with."""
        if "id_tipo_proc:" not in request.fields["partialfields"]:
            raise AssertionError("Next page requested without the search filter")
        inicio = request.url.split("inicio=")[1].split("&")[0]
        if inicio in self.page_failures:
            raise self.page_failures[inicio]
        return self._listing(request.url, self.pages_by_inicio[inicio])

    def _listing(self, url: str, body: bytes) -> HttpResponse:
        page = parse_search_results_page(url, body, expected_first=_first_index(body), charset=ISO_8859_1) if b"pesquisaTituloRegistro" in body else None
        for case in page.cases if page else ():
            self._number_by_case_url[case.public_url] = case.formatted_number
        return html_response(url, body)

    def _case(self, request: HttpRequest) -> HttpResponse:
        if self.raise_on_case_page is not None:
            raise self.raise_on_case_page
        if self.expired_url_marker and self.expired_url_marker in request.url:
            raise HTTPError(request.url, 404, "Expired", {}, None)
        number = self._number_by_case_url.get(request.url, CASE_NUMBER)
        return html_response(request.url, self._case_page.replace(CASE_NUMBER, number).encode(ISO_8859_1))

    def _document(self, request: HttpRequest) -> HttpResponse:
        document_id = self._document_id_by_url[request.url]
        if document_id in self.document_failures:
            raise self.document_failures[document_id]
        return HttpResponse(request.url, self.document_body, "application/pdf", "")


def _first_index(body: bytes) -> int:
    match = re.search(rb"Exibindo (\d+)", body)
    return int(match[1]) if match else 1


class CliRun:
    """Runs ``sei-collector`` against a temporary workspace with the portal patched out."""

    def __init__(self, root: Path, portal: FakeSeiPortal) -> None:
        self.root = root
        self.portal = portal
        self.config = root / "config.toml"
        self.config.write_bytes(CONFIG_TEMPLATE.read_bytes())
        self.skip_document_types([])
        self.stderr = ""

    def skip_document_types(self, types: list[str]) -> None:
        """Replace the template's list of document types left out of the download (none by default, so tests see every document)."""
        text = self.config.read_text(encoding="utf-8")
        listed = ", ".join(json.dumps(name, ensure_ascii=False) for name in types)
        text, replaced = re.subn(r"^skip_document_types = \[.*?\]", f"skip_document_types = [{listed}]", text, count=1, flags=re.DOTALL | re.MULTILINE)
        if not replaced:
            raise AssertionError("config.toml sem collection.skip_document_types")
        self.config.write_text(text, encoding="utf-8")

    def invoke(self, *args: str) -> tuple[int, dict[str, object]]:
        with patch("sei_collector.portal.http_client.SeiHttpClient.fetch", side_effect=self.portal.fetch):
            with redirect_stderr(io.StringIO()) as err, redirect_stdout(io.StringIO()) as out:
                code = main([*args, "--config", str(self.config)])
        self.stderr = err.getvalue()
        lines = [line for line in out.getvalue().splitlines() if line.strip()]
        return code, json.loads(lines[-1]) if lines else {}

    @property
    def database_path(self) -> Path:
        return self.root / "var" / "data" / "cade.sqlite3"


class WorkspaceTestCase(unittest.TestCase):
    """Gives each test a CliRun in a throwaway directory with a fake portal."""

    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.portal = FakeSeiPortal()
        self.cli = CliRun(Path(directory.name), self.portal)

    def database(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.cli.database_path)
        self.addCleanup(connection.close)
        return connection
