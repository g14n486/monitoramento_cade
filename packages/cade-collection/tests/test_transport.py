import tempfile
import tomllib
import unittest
from pathlib import Path
from urllib.error import HTTPError
from unittest.mock import patch

from cade_collection.collection_catalog import CollectionCatalog
from cade_collection.case_collection import SourcePaused
from cade_shared.http_models import HttpRequest, HttpResponse
from cade_collection.sei_http_session import SeiHttpSession

URL = "https://sei.cade.gov.br/publico"


class TransportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.archive = CollectionCatalog(self.root)
        self.addCleanup(self.archive.close)
        config = tomllib.loads((Path(__file__).resolve().parents[3] / "config.toml").read_text())
        self.source = config["sources"]["sei"]
        self.source["headers"]["User-Agent"] = "Teste local"
        self.source["min_interval_seconds"] = 0
        self.transport = SeiHttpSession(self.source, self.archive, self.root)

    def test_default_configuration_identifies_client_without_requiring_email(self):
        config = tomllib.loads((Path(__file__).resolve().parents[3] / "config.toml").read_text())
        self.transport.config["headers"] = config["sources"]["sei"]["headers"]
        response = HttpResponse(URL, b"<html>Pesquisa</html>", "text/html")
        with patch.object(self.transport, "download", return_value=response) as download:
            self.assertEqual(self.transport.fetch(HttpRequest(URL)), response)
        user_agent = download.call_args.args[0].get_header("User-agent")
        self.assertEqual(user_agent, "CadeMonitor/0.1")

    def test_retry_after_survives_new_client(self):
        error = HTTPError(URL, 429, "Too many", {"Retry-After": "3600"}, None)
        with patch.object(self.transport, "download", side_effect=error), self.assertRaises(SourcePaused):
            self.transport.fetch(HttpRequest(URL))
        new = SeiHttpSession(self.source, self.archive, self.root)
        with patch.object(new, "download") as download, self.assertRaises(SourcePaused):
            new.fetch(HttpRequest(URL))
        download.assert_not_called()

    def test_http_200_challenge_suspends_source(self):
        challenge = HttpResponse(URL, b'<input name="txtCaptcha">', "text/html")
        with patch.object(self.transport, "download", return_value=challenge), self.assertRaises(SourcePaused):
            self.transport.fetch(HttpRequest(URL))
        with patch.object(self.transport, "download") as download, self.assertRaises(SourcePaused):
            self.transport.fetch(HttpRequest(URL))
        download.assert_not_called()

    def test_304_uses_conditional_get(self):
        error = HTTPError(URL, 304, "Not modified", {}, None)
        with patch.object(self.transport, "download", side_effect=error) as download:
            result = self.transport.fetch(HttpRequest(URL), {"etag": '"v1"', "modified": ""})
        self.assertIsNone(result)
        self.assertEqual(download.call_args.args[0].get_header("If-none-match"), '"v1"')

    def test_streamed_response_preserves_original_bytes_and_discards_partial_download(self):
        from http.client import HTTPResponse
        from io import BufferedReader, BytesIO
        from unittest.mock import Mock
        from time import monotonic
        from urllib.request import Request as HTTPRequest

        body = b"%PDF-" + b"x" * 100_000
        for declared, complete in ((len(body), True), (len(body) + 10, False)):
            headers = f"HTTP/1.1 200 OK\r\nContent-Type: application/pdf\r\nContent-Length: {declared}\r\n\r\n"
            raw = BytesIO(headers.encode() + body)
            raw._sock = Mock()
            stream = HTTPResponse(Mock(makefile=Mock(return_value=BufferedReader(raw))))
            stream.begin()
            stream.url = URL
            with patch.object(self.transport.opener, "open", return_value=stream):
                if complete:
                    response = self.transport.download(HTTPRequest(URL), monotonic() + 2)
                    self.assertEqual(response.read(), body)
                    response.close()
                else:
                    with self.assertRaises(ConnectionError):
                        self.transport.download(HTTPRequest(URL), monotonic() + 2)
            self.assertEqual(list(self.root.glob("*.part")), [])
