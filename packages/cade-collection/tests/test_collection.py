import tempfile
import unittest
from pathlib import Path

from cade_collection.collection_catalog import CollectionCatalog
from cade_collection.case_collection import SeiCaseCollection
from cade_shared.http_models import HttpRequest, HttpResponse

BASE = "https://sei.cade.gov.br/search"
NUMBER = "08700.001234/2026-12"
CASE = "/md_pesq_processo_exibir.php?id=1"
FORM = """<form method="post"><input name="txtProtocoloPesquisa">
<input name="txtDataInicio"><input name="txtDataFim">
<input name="chkSinProcessos" type="checkbox" value="P">
<select name="selTipoProcedimentoPesquisa"><option value="100">AC</option></select>
</form>"""
LISTING = f"""<div class="pesquisaBarraD">1 resultado</div>
<table><tr class="pesquisaTituloRegistro"><td>AC nº <a href="{CASE}">{NUMBER}</a></td></tr></table>"""
INVENTORY = f"""<table id="tblCabecalho">
<tr><td>Processo:</td><td>{NUMBER}</td></tr>
<tr><td>Tipo:</td><td>AC</td></tr>
<tr><td>Data de Registro:</td><td>01/12/2026</td></tr>
<tr><td>Interessados:</td><td>Empresa Alfa<br>Empresa Beta</td></tr>
</table><h1>{NUMBER}</h1><table id="tblDocumentos"><tr><th>SEI</th></tr>
<tr><td></td><td><a onclick="window.open('md_pesq_documento_consulta_externa.php?id=1')">123</a></td>
<td>Voto</td><td>01/12/2026</td><td></td><td>SG</td></tr>
<tr><td></td><td>124</td><td>Anexo restrito</td><td></td><td></td><td>SG</td></tr></table>"""


class Portal:
    def __init__(self):
        self.calls = []
        self.listing = LISTING
        self.pdf = b"%PDF-1.4\ntest fixture\n%%EOF"

    def session(self, scope):
        pass

    def fetch(self, request, validators=None):
        self.calls.append(request)
        if request.fields is not None:
            assert request.fields["chkSinProcessos"] == "P"
            body = self.listing
        elif request.url == BASE:
            body = FORM
        elif "processo_exibir" in request.url:
            body = INVENTORY
        elif "documento_consulta" in request.url:
            return HttpResponse(request.url, self.pdf, "application/pdf")
        else:
            raise ValueError("Página indisponível")
        return HttpResponse(request.url, body.encode(), "text/html")


class CollectionTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.archive = CollectionCatalog(Path(directory.name))
        self.addCleanup(self.archive.close)
        self.portal = Portal()
        self.collector = SeiCaseCollection(self.archive, self.portal, BASE, "rodada")

    def test_discovery_then_single_case_reuses_confirmed_snapshots(self):
        cases = self.collector.discover_cases("100", "01/12/2026", "08/12/2026")
        self.assertEqual([case["number"] for case in cases], [NUMBER])
        self.assertFalse((self.archive.root / "sei/search_snapshots").exists())
        self.assertEqual(self.archive.db.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0], 0)
        self.assertEqual(len(self.portal.calls), 2)
        self.collector.collect_case(cases[0])
        self.assertEqual(len(self.portal.calls), 4)
        self.collector.collect_case(self.collector.find_case_by_number(NUMBER))
        self.assertEqual(len(self.portal.calls), 4)
        self.assertEqual(self.archive.db.execute("select count(*) from snapshots").fetchone()[0], 2)

    def test_unknown_listing_is_pending_and_can_be_retried(self):
        self.portal.listing = "<html>Indisponível</html>"
        with self.assertRaises(ValueError):
            self.collector.discover_cases("100", "01/12/2026", "08/12/2026")
        self.portal.listing = '<div class="sem-resultado">Nenhum protocolo</div>'
        self.assertEqual(self.collector.discover_cases("100", "01/12/2026", "08/12/2026"), [])

    def test_missing_next_page_does_not_confirm_coverage(self):
        self.portal.listing = LISTING.replace("1 resultado", "Exibindo 1 - 1 de 2")
        with self.assertRaises(ValueError):
            self.collector.discover_cases("100", "01/12/2026", "08/12/2026")

    def test_resume_after_second_page_failure_only_retries_missing_page(self):
        from unittest.mock import patch
        self.portal.listing = LISTING.replace("1 resultado", "Exibindo 1 - 1 de 2") + (
            """<a href="javascript:pagina.ir('/page2')">Próxima</a>""")
        with self.assertRaisesRegex(ValueError, "indisponível"):
            self.collector.discover_cases("100", "01/12/2026", "08/12/2026")
        second = LISTING.replace(NUMBER, "08700.009999/2026-10").replace("1 resultado", "Exibindo 2 - 2 de 2")
        with patch.object(self.portal, "fetch", return_value=HttpResponse(BASE, second.encode(), "text/html")) as fetch:
            cases = self.collector.discover_cases("100", "01/12/2026", "08/12/2026")
            self.assertEqual(len(cases), 2)
            fetch.assert_called_once()
            self.assertTrue(fetch.call_args.args[0].url.endswith("/page2"))

    def test_repeated_page_remains_incomplete(self):
        from unittest.mock import patch
        self.portal.listing = LISTING.replace("1 resultado", "Exibindo 1 - 1 de 2") + '<a href="/page2">Próxima</a>'
        fetch = self.portal.fetch
        def repeating(request, validators=None):
            if request.url.endswith("/page2"):
                return HttpResponse(BASE, self.portal.listing.encode(), "text/html")
            return fetch(request, validators)
        with patch.object(self.portal, "fetch", repeating), self.assertRaises(ValueError):
            self.collector.discover_cases("100", "01/12/2026", "08/12/2026")
        self.assertEqual(self.archive.db.execute("select status from coverage").fetchone()[0], "incompleta")

    def test_changed_document_keeps_both_versions(self):
        case = self.collector.find_case_by_number(NUMBER)
        self.collector.collect_case(case)
        self.portal.pdf += b" rectification"
        revisit = SeiCaseCollection(self.archive, self.portal, BASE, "segunda", revisit=True)
        revisit.collect_case(case)
        versions = self.archive.db.execute("select sha256 from snapshots where item like '%/document/123'").fetchall()
        self.assertEqual(len(set(row[0] for row in versions)), 2)
        self.assertTrue(all(self.archive.original_path(row[0]).is_file() for row in versions))

    def test_transfer_failure_resumes_after_confirmed_document(self):
        from unittest.mock import patch
        public_pair = INVENTORY.replace("<td>124</td>", '<td><a href="/second">124</a></td>')
        fetch = self.portal.fetch
        def interrupt(request, validators=None):
            if "processo_exibir" in request.url:
                return HttpResponse(request.url, public_pair.encode(), "text/html")
            return fetch(request, validators)
        case = self.collector.find_case_by_number(NUMBER)
        with patch.object(self.portal, "fetch", interrupt), self.assertRaisesRegex(ValueError, "124"):
            self.collector.collect_case(case)
        with patch.object(self.portal, "fetch", return_value=HttpResponse(BASE, self.portal.pdf, "application/pdf")) as retry:
            self.collector.collect_case(case)
            retry.assert_called_once()
            self.assertTrue(retry.call_args.args[0].url.endswith("/second"))

    def test_expired_inventory_link_is_rediscovered_by_number(self):
        from unittest.mock import patch
        from urllib.error import HTTPError
        case = self.collector.discover_cases("100", "01/12/2026", "08/12/2026")[0]
        self.portal.listing = LISTING.replace("id=1", "id=2")
        fetch = self.portal.fetch
        def expired(request, validators=None):
            if request.url == case["url"]:
                raise HTTPError(request.url, 404, "Expired", {}, None)
            return fetch(request, validators)
        with patch.object(self.portal, "fetch", expired):
            self.collector.collect_case(case)
        self.assertTrue(self.collector.find_case_by_number(NUMBER)["url"].endswith("id=2"))

    def test_not_modified_document_reuses_bytes_in_new_observation(self):
        from unittest.mock import patch
        fetch = self.portal.fetch
        def with_etag(request, validators=None):
            result = fetch(request, validators)
            if result.media == "application/pdf":
                if validators:
                    self.assertEqual(validators["etag"], '"piece-v1"')
                    return None
                return HttpResponse(result.url, result.body, result.media, '"piece-v1"')
            return result
        with patch.object(self.portal, "fetch", with_etag):
            case = self.collector.find_case_by_number(NUMBER)
            self.collector.collect_case(case)
            SeiCaseCollection(self.archive, self.portal, BASE, "nova", revisit=True).collect_case(case)
        versions = self.archive.db.execute("select sha256 from snapshots where item like '%/document/123'").fetchall()
        self.assertEqual(len(versions), 2)
        self.assertEqual(versions[0][0], versions[1][0])
        self.assertEqual(self.archive.original_path(versions[0][0]).read_bytes(), self.portal.pdf)
