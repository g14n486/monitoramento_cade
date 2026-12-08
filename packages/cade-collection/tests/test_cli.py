import io
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from cade_collection.cli import main
from test_collection import FORM, LISTING, NUMBER, Portal, HttpResponse


class CommandTests(unittest.TestCase):
    def test_discover_collect_all_and_list_catalog_offline(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "config.toml"
            template = Path(__file__).resolve().parents[3] / "config.toml"
            config.write_bytes(template.read_bytes())
            calls = []
            portal = Portal()
            def fetch(request, validators=None):
                calls.append(request)
                if "pesquisar.php" in request.url:
                    body = FORM.replace('<option value="100">', '<option value="999">Outro tipo</option><option value="100000513">AC</option><option value="100000512">')
                    if request.fields is not None:
                        body = LISTING if request.fields["selTipoProcedimentoPesquisa"] == "100000512" else (
                            '<div class="sem-resultado">Nenhum protocolo</div>')
                    return HttpResponse(request.url, body.encode(), "text/html")
                return portal.fetch(request, validators)
            flags = ["--config", str(config)]
            period = flags + ["--from", "2026-12-01", "--to", "2026-12-08"]
            with patch("cade_collection.sei_http_session.SeiHttpSession.fetch", side_effect=fetch), redirect_stderr(io.StringIO()):
                with redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(main(["discover", *flags]), 0)
                self.assertEqual(json.loads(output.getvalue())["numero_processo"], NUMBER)
                found = json.loads(output.getvalue())
                self.assertEqual(found["interessados"], ["Empresa Alfa", "Empresa Beta"])
                self.assertEqual(found["data_registro"], "2026-12-01")
                searches = [call for call in calls if call.fields]
                self.assertEqual({call.fields["selTipoProcedimentoPesquisa"] for call in searches},
                                 {"999", "100000512", "100000513"})
                self.assertTrue(all(call.fields["txtDataInicio"] == "" for call in searches))
                first_inventory = next(index for index, call in enumerate(calls) if "processo_exibir" in call.url)
                self.assertEqual(sum(call.fields is not None for call in calls[:first_inventory]), 3)
                self.assertFalse(any("documento_consulta" in call.url for call in calls))
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(main(["collect", *period]), 0)
                    self.assertEqual(main(["collect", "--case", NUMBER, *flags]), 0)
                self.assertEqual(sum("documento_consulta" in call.url for call in calls), 1)
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(main(["cases", *flags]), 0)
            self.assertEqual(json.loads(output.getvalue())["numero_processo"], NUMBER)
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(main(["cases", "--interested", "Ausente", *flags]), 0)
            self.assertEqual(output.getvalue(), "")
            self.assertTrue((root / "var/data/sei/acervo.sqlite3").exists())
            self.assertTrue((root / "var/data/sei/cases/08700001234202612/processo.json").exists())
            with closing(sqlite3.connect(root / "var/cache/sei/catalog/collection.sqlite3")) as catalog:
                digest, = catalog.execute("SELECT sha256 FROM snapshots WHERE item LIKE '%/document/123'").fetchone()
                relative_path, = catalog.execute("SELECT relative_path FROM artifact_files WHERE sha256=?", (digest,)).fetchone()
            self.assertEqual((root / "var/cache" / relative_path).read_bytes(), portal.pdf)
            self.assertIn("sei/cases/08700001234202612/documents/123/", relative_path)

    def test_single_case_command_generates_run_identifier(self):
        from cade_collection.cli import arguments
        args = arguments(["collect", "08700.002228/2024-34"])
        self.assertEqual(args.case, "08700.002228/2024-34")
        self.assertTrue(args.observation_key)

    def test_discovery_defaults_to_all_dates(self):
        from cade_collection.cli import arguments
        args = arguments(["discover"])
        self.assertIsNone(args.start)
        self.assertIsNone(args.end)
        self.assertTrue(args.observation_key)

    def test_interrupted_case_command_resumes_automatically(self):
        from cade_collection.cli import arguments
        from cade_collection.collection_catalog import CollectionCatalog
        with tempfile.TemporaryDirectory() as directory:
            with closing(CollectionCatalog(Path(directory))) as repository:
                first = arguments(["collect", NUMBER])
                first_run = repository.resume_or_start_collection(first)
                retry = arguments(["collect", NUMBER])
                self.assertEqual(repository.resume_or_start_collection(retry), first_run)
                repository.finish_collection(first_run, 0)
                next_check = arguments(["collect", NUMBER])
                self.assertNotEqual(repository.resume_or_start_collection(next_check), first_run)

    def test_legacy_catalog_keeps_original_snapshots_accessible(self):
        from cade_collection.collection_catalog import CollectionCatalog
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            # Build a previous installation using the same schema, then relocate its catalog.
            with closing(CollectionCatalog(root)) as repository:
                repository.record_snapshot("previous", "case/08700001234202612/document/123",
                                   HttpResponse("https://sei.cade.gov.br/piece", b"%PDF-legacy", "application/pdf"), {})
                digest = repository.find_latest_snapshot("case/08700001234202612/document/123")["sha256"]
                original = repository.original_path(digest)
                legacy = root / "objects" / digest[:2] / digest
                legacy.parent.mkdir(parents=True)
                original.rename(legacy)
                repository.db.execute("DELETE FROM artifact_files")
                repository.db.commit()
            (root / "sei/catalog/collection.sqlite3").rename(root / "catalog.sqlite3")
            with closing(CollectionCatalog(root)) as repository:
                self.assertEqual(repository.original_path(digest).read_bytes(), b"%PDF-legacy")
