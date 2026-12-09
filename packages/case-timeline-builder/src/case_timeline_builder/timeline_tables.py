"""Tables owned by this package. The core schema (and its ``user_version``) is never touched.

Two kinds of tables, kept apart on purpose:
- every table except ``case_timeline_recorded_values`` is *derived*: rebuilt from the collected case (and the
  dictionaries) on every build. The layout is in ``timeline_schema.py``.
- ``case_timeline_recorded_values`` is *recorded*: values read from documents by whoever fills the table later.
  A build never deletes or rewrites it. It is keyed by (case, variable, source row), which does not change
  between builds, so a recorded value survives any rebuild and is joined back onto its row when reading.
"""

import sqlite3

from cade_core.exceptions import DatabaseSchemaError
from .timeline_schema import TABLES_DDL, VIEWS_DDL

TIMELINE_SCHEMA_VERSION = 4



def ensure_timeline_tables(connection: sqlite3.Connection) -> None:
    """Create the tables; refuse a database whose timeline tables carry another version."""
    connection.execute("CREATE TABLE IF NOT EXISTS case_timeline_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) STRICT")
    _upgrade_older_versions(connection)
    connection.executescript(TABLES_DDL)
    connection.executescript(VIEWS_DDL)
    row = connection.execute("SELECT value FROM case_timeline_meta WHERE key = 'schema_version'").fetchone()
    if row is None:
        connection.execute("INSERT INTO case_timeline_meta (key, value) VALUES ('schema_version', ?)", (str(TIMELINE_SCHEMA_VERSION),))
    elif row[0] != str(TIMELINE_SCHEMA_VERSION):
        raise DatabaseSchemaError(
            f"Tabelas da linha do tempo na versão {row[0]}; esperado {TIMELINE_SCHEMA_VERSION}. "
            "As linhas derivadas podem ser apagadas e reconstruídas; os valores registrados (case_timeline_recorded_values) devem ser migrados."
        )


# Children first. Tables of earlier versions with another shape (the version 4 parties no longer carry CNAEs).
_DERIVED_TABLES_BEFORE_VERSION_4 = ("case_timeline_observation_candidates", "case_timeline_participations", "case_timeline_observations",
                                    "case_timeline_document_texts", "case_timeline_parties", "case_timeline_documents", "case_timeline_entities")


def _upgrade_older_versions(connection: sqlite3.Connection) -> None:
    """Versions 1 to 3 kept derived tables with another shape: drop and recreate them. Recorded values are untouched."""
    row = connection.execute("SELECT value FROM case_timeline_meta WHERE key = 'schema_version'").fetchone()
    if row is None or row[0] == str(TIMELINE_SCHEMA_VERSION) or row[0] not in ("1", "2", "3"):
        return
    connection.execute("PRAGMA foreign_keys = OFF")
    for table in _DERIVED_TABLES_BEFORE_VERSION_4:
        connection.execute(f"DROP TABLE IF EXISTS {table}")
    columns = {r[1] for r in connection.execute("PRAGMA table_info(case_timeline_builds)")}
    if columns and "dictionaries_hash" not in columns:
        connection.execute("ALTER TABLE case_timeline_builds ADD COLUMN dictionaries_hash TEXT NOT NULL DEFAULT ''")
    connection.execute("UPDATE case_timeline_meta SET value = ? WHERE key = 'schema_version'", (str(TIMELINE_SCHEMA_VERSION),))
    connection.execute("PRAGMA foreign_keys = ON")
