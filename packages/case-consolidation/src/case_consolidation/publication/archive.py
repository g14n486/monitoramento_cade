"""Write the dashboard's files from the consolidated base: ``case-consolidation publish``.

The dossiers are written first (``dossier_files``). The database is then built beside the target with no journal, indexed and
analysed after the rows are in, compacted, and put in place by a rename: a dashboard serving the previous file never sees a
half-written one. sql.js reads one file and ignores any WAL sidecar, so it is a single file in rollback-journal mode. Last,
the dossiers of cases no longer published are removed.
"""

import json
import os
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from run_toolkit.exceptions import CadeError

from case_consolidation.publication.archive_schema import ARCHIVE_CONTRACT, ARCHIVE_INDEXES_DDL, ARCHIVE_TABLES_DDL
from case_consolidation.publication.case_records import DOSSIER_FOLDER, case_row, dossiers, tag_rows
from case_consolidation.publication.dossier_files import remove_stale, write_dossiers
from case_consolidation.publication.report_actors import actor_sections
from case_consolidation.publication.report_cases import case_sections
from case_consolidation.publication.snapshot import PublishedCase, read_cases, read_meetings

__all__ = ["ARCHIVE_CONTRACT", "ArchiveSummary", "write_archive"]


class PublicationError(CadeError, ValueError):
    """The consolidated base cannot be published."""


@dataclass(frozen=True, slots=True)
class ArchiveSummary:
    cases: int
    report_entries: int
    size_bytes: int
    dossiers_written: int
    dossiers_removed: int


def write_archive(consolidated_path: Path, target: Path, extracted_on: str | None = None) -> ArchiveSummary:
    if not consolidated_path.exists():
        raise PublicationError(f"{consolidated_path} não existe: rode 'case-consolidation build' antes de publicar.")
    temporary = target.with_name(target.name + ".tmp")
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary.unlink(missing_ok=True)
    folder = target.parent / DOSSIER_FOLDER
    with closing(sqlite3.connect(f"file:{consolidated_path}?mode=ro", uri=True)) as consolidated, closing(sqlite3.connect(temporary)) as archive:
        cases = _sorted_cases(consolidated)
        consolidated.row_factory = None
        names, written = write_dossiers(folder, dossiers(consolidated, cases))
        consolidated.row_factory = sqlite3.Row
        archive.executescript("PRAGMA journal_mode = OFF; PRAGMA synchronous = OFF;" + ARCHIVE_TABLES_DDL)
        entries = _fill(consolidated, archive, cases, extracted_on or _last_page_read(consolidated))
        archive.executescript(ARCHIVE_INDEXES_DDL + "ANALYZE;")
        archive.commit()
        archive.execute("VACUUM")
        archive.execute("PRAGMA journal_mode = DELETE")
    os.replace(temporary, target)
    removed = remove_stale(folder, names)
    return ArchiveSummary(len(cases), entries, target.stat().st_size, written, removed)


def _sorted_cases(consolidated: sqlite3.Connection) -> list[PublishedCase]:
    cases = read_cases(consolidated)
    return [cases[number] for number in sorted(cases)]


def _fill(consolidated: sqlite3.Connection, archive: sqlite3.Connection, ordered: list[PublishedCase], extracted_on: str) -> int:
    archive.executemany("INSERT INTO cases VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (case_row(c) for c in ordered))
    archive.executemany("INSERT INTO case_tags (kind, value, number) VALUES (?,?,?)", (tag for c in ordered for tag in tag_rows(c)))
    sections = {**case_sections(ordered, extracted_on), **actor_sections(ordered, read_meetings(consolidated))}
    rows = [(section, ordinal, label, json.dumps(value, ensure_ascii=False, separators=(",", ":")))
            for section, entries in sections.items() for ordinal, (label, value) in enumerate(entries.items())]
    archive.executemany("INSERT INTO report (section, ordinal, label, value) VALUES (?,?,?,?)", rows)
    published_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    archive.executemany("INSERT INTO meta (key, value) VALUES (?,?)",
                        [("contrato", ARCHIVE_CONTRACT), ("data_extracao", extracted_on), ("publicado_em", published_at)])
    return len(rows)


def _last_page_read(consolidated: sqlite3.Connection) -> str:
    """The day the collector last read a process page: the date the data is as of."""
    last = consolidated.execute("SELECT MAX(pagina_lida_em) FROM processo").fetchone()[0]
    return (last or "")[:10]
