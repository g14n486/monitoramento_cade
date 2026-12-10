import tempfile
import unittest
from pathlib import Path

from sei_collector.portal.http_models import HttpRequest, HttpResponse


class HttpModelsTests(unittest.TestCase):
    def test_http_response_reads_and_removes_temp_file_on_close(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            temp_file = Path(directory) / "download.part"
            temp_file.write_bytes(b"document-bytes")
            request = HttpRequest("https://sei.cade.gov.br/doc")
            self.assertIsNone(request.fields)
            response = HttpResponse(request.url, temp_file, "application/pdf")
            self.assertEqual(response.read(8), b"document")
            response.close()
            self.assertFalse(temp_file.exists())


if __name__ == "__main__":
    unittest.main()
