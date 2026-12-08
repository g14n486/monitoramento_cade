"""Immutable response bodies and resumable, observation-scoped checkpoints."""
import hashlib
import json
import os
import sqlite3
import shutil
import time
from pathlib import Path

from cade_shared.atomic_files import write_file_atomically


class CollectionCatalog:
    def __init__(self, root: Path, cache_root: Path | None = None):
        root.mkdir(parents=True, exist_ok=True)
        catalog_directory = (cache_root or root) / "sei" / "catalog"
        catalog_directory.mkdir(parents=True, exist_ok=True)
        catalog_path = catalog_directory / "collection.sqlite3"
        previous_catalog = root / "sei" / "catalog" / "collection.sqlite3"
        legacy_catalog = previous_catalog if cache_root and previous_catalog.exists() else root / "catalog.sqlite3"
        if legacy_catalog.exists() and not catalog_path.exists():
            pending_catalog = catalog_path.with_suffix(".migrating")
            legacy = sqlite3.connect(legacy_catalog)
            destination = sqlite3.connect(pending_catalog)
            try:
                legacy.backup(destination)
            finally:
                destination.close()
                legacy.close()
            os.replace(pending_catalog, catalog_path)
        self.db = sqlite3.connect(catalog_path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS artifact_files (
                sha256 TEXT PRIMARY KEY, relative_path TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS collection_runs (
                run_id TEXT PRIMARY KEY, scope TEXT, started REAL, status TEXT
            );
            CREATE TABLE IF NOT EXISTS snapshots (
                observation TEXT, item TEXT, url TEXT, captured REAL, sha256 TEXT,
                size INTEGER, media TEXT, etag TEXT, modified TEXT, parsed TEXT,
                PRIMARY KEY (observation, item)
            );
            CREATE TABLE IF NOT EXISTS resultados_pesquisa (
                observation TEXT, item TEXT, resultado TEXT, PRIMARY KEY(observation,item)
            );
            CREATE TABLE IF NOT EXISTS rejected (
                observation TEXT, item TEXT, url TEXT, captured REAL, sha256 TEXT, reason TEXT
            );
            CREATE TABLE IF NOT EXISTS cases (
                number_id TEXT PRIMARY KEY, metadata TEXT
            );
            CREATE TABLE IF NOT EXISTS coverage (
                observation TEXT, item TEXT, status TEXT, reason TEXT,
                PRIMARY KEY (observation, item)
            );
            CREATE TABLE IF NOT EXISTS host_policy (
                host TEXT PRIMARY KEY, resume_at REAL, suspended TEXT
            );
        """)
        self.catalog_directory = catalog_directory
        self.root = root
        self.raw_root = cache_root or root
        pasta_pesquisas = root / "sei" / "search_snapshots"
        if pasta_pesquisas.exists() or self.db.execute(
                "SELECT 1 FROM snapshots WHERE item LIKE 'search/%' LIMIT 1").fetchone():
            with self.acquire_writer_lock():
                self.migrar_pesquisas()
                self.remover_html_pesquisas(pasta_pesquisas)
        self.organize_legacy_originals()
        if cache_root is not None:
            self.relocate_legacy_catalogs(root)

    def ler_resultado_pesquisa(self, observation, item):
        row = self.db.execute("SELECT resultado FROM resultados_pesquisa WHERE observation=? AND item=?",
                              (observation, item)).fetchone()
        return json.loads(row[0]) if row else None

    def salvar_resultado_pesquisa(self, observation, item, page):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO resultados_pesquisa VALUES (?,?,?)",
                            (observation, item, json.dumps(page)))
            self.db.executemany("INSERT OR REPLACE INTO cases VALUES (?,?)",
                                [(case["id"], json.dumps(case)) for case in page["cases"]])

    def migrar_pesquisas(self):
        with self.db:
            self.db.execute("""INSERT OR IGNORE INTO resultados_pesquisa
                SELECT observation,item,parsed FROM snapshots WHERE item LIKE 'search/%/page/%'""")
            self.db.execute("DELETE FROM snapshots WHERE item LIKE 'search/%'")
            self.db.execute("DELETE FROM rejected WHERE item LIKE 'search/%'")
            self.db.execute("""DELETE FROM artifact_files WHERE relative_path LIKE 'sei/search_snapshots/%'
                AND sha256 NOT IN (SELECT sha256 FROM snapshots UNION SELECT sha256 FROM rejected)""")

    def remover_html_pesquisas(self, directory):
        referenced = {row[0] for row in self.db.execute(
            "SELECT relative_path FROM artifact_files WHERE relative_path LIKE 'sei/search_snapshots/%'")}
        for path in directory.glob("*/*.html"):
            if path.is_symlink() or str(path.relative_to(self.root)) in referenced:
                continue
            with path.open("rb") as body:
                if hashlib.file_digest(body, "sha256").hexdigest() != path.stem:
                    continue
            path.unlink()
        for folder in directory.glob("*"):
            if folder.is_dir() and not folder.is_symlink() and not any(folder.iterdir()):
                folder.rmdir()
        if directory.is_dir() and not any(directory.iterdir()):
            directory.rmdir()

    def relocate_legacy_catalogs(self, root):
        backup_directory = self.catalog_directory / "previous_layout"
        for source in (root / "catalog.sqlite3", root / "sei" / "catalog" / "collection.sqlite3"):
            if not source.exists():
                continue
            backup_directory.mkdir(parents=True, exist_ok=True)
            destination = backup_directory / (str(time.time_ns()) + "_" + source.name)
            shutil.move(str(source), destination)

    def organize_legacy_originals(self):
        originals = self.db.execute(
            "SELECT item,sha256,media FROM snapshots WHERE sha256 NOT IN (SELECT sha256 FROM artifact_files)"
        ).fetchall()
        for original in originals:
            legacy_path = self.original_path(original["sha256"])
            if legacy_path.is_file():
                self.save_original_body(legacy_path, original["item"], original["media"])

    def acquire_writer_lock(self):
        # A separate SQLite connection holds the OS lock across short catalog commits.
        return WriterLock(self.catalog_directory / "writer.sqlite3")

    def close(self):
        self.db.close()

    def find_snapshot(self, observation, item):
        return self.db.execute("SELECT * FROM snapshots WHERE observation=? AND item=?",
                               (observation, item)).fetchone()

    def find_latest_snapshot(self, item):
        return self.db.execute("SELECT * FROM snapshots WHERE item=? ORDER BY captured DESC LIMIT 1",
                               (item,)).fetchone()

    def original_path(self, digest):
        record = self.db.execute("SELECT relative_path FROM artifact_files WHERE sha256=?", (digest,)).fetchone()
        if record:
            cached = self.raw_root / record[0]
            legacy = self.root / record[0]
            return legacy if not cached.exists() and legacy.exists() else cached
        return self.root / "objects" / digest[:2] / digest

    def artifact_directory(self, item):
        parts = item.split("/")
        if parts[0] == "case":
            case_root = self.raw_root / "sei" / "cases" / parts[1]
            if "document" in parts:
                return case_root / "documents" / parts[-1]
            return case_root / "inventory_snapshots"
        raise ValueError(f"Somente páginas de processo e peças têm originais: {item}")

    def resume_or_start_collection(self, selection):
        scope = json.dumps(dict(command=selection.command, case=getattr(selection, "case", None),
                                start=str(selection.start), end=str(selection.end),
                                case_type=selection.case_type), sort_keys=True)
        previous = self.db.execute(
            "SELECT run_id FROM collection_runs WHERE scope=? AND status='incompleta' ORDER BY started DESC LIMIT 1",
            (scope,)).fetchone()
        if previous and not getattr(selection, "revisit", False):
            return previous[0]
        run_id = selection.observation_key
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO collection_runs VALUES (?,?,?,?)",
                            (run_id, scope, time.time(), "incompleta"))
        return run_id

    def finish_collection(self, run_id, exit_code):
        with self.db:
            self.db.execute("UPDATE collection_runs SET status=? WHERE run_id=?",
                            ("completa" if exit_code == 0 else "incompleta", run_id))

    def save_original_body(self, body, item, media):
        digest = self.content_digest(body)
        extensions = {"text/html": ".html", "application/pdf": ".pdf", "application/zip": ".zip"}
        path = self.artifact_directory(item) / (digest + extensions.get(media, ".bin"))
        if not path.exists():
            write_file_atomically(path, body)
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO artifact_files VALUES (?,?)",
                            (digest, str(path.relative_to(self.raw_root))))
        return digest

    @staticmethod
    def content_digest(body):
        if isinstance(body, bytes):
            return hashlib.sha256(body).hexdigest()
        with body.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest()

    def record_rejected_response(self, observation, item, response, reason):
        digest = self.content_digest(response.body)
        path = self.catalog_directory.parent / "unprocessed" / digest
        if not path.exists():
            write_file_atomically(path, response.body)
        with self.db:
            self.db.execute("INSERT INTO rejected VALUES (?,?,?,?,?,?)",
                            (observation, item, response.url, time.time(), digest, reason))

    def record_snapshot(self, observation, item, response, parsed, cases=()):
        digest = self.save_original_body(response.body, item, response.media)
        size = self.original_path(digest).stat().st_size
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO snapshots VALUES (?,?,?,?,?,?,?,?,?,?)",
                            (observation, item, response.url, time.time(), digest, size,
                             response.media, response.etag, response.modified, json.dumps(parsed)))
            self.db.executemany("INSERT OR REPLACE INTO cases VALUES (?,?)",
                                ((case["id"], json.dumps(case)) for case in cases))

    def reuse_snapshot(self, observation, snapshot):
        with self.db:
            self.db.execute("""INSERT OR REPLACE INTO snapshots
                SELECT ?,item,url,captured,sha256,size,media,etag,modified,parsed
                FROM snapshots WHERE observation=? AND item=?""",
                            (observation, snapshot["observation"], snapshot["item"]))

    def record_coverage(self, observation, item, status, reason=""):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO coverage VALUES (?,?,?,?)",
                            (observation, item, status, reason))


class WriterLock:
    def __init__(self, path):
        self.path = path

    def __enter__(self):
        self.connection = sqlite3.connect(self.path, timeout=0)
        try:
            self.connection.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as exc:
            self.connection.close()
            raise ValueError("Outra coleta mantém a trava de escrita.") from exc

    def __exit__(self, *_):
        self.connection.close()
