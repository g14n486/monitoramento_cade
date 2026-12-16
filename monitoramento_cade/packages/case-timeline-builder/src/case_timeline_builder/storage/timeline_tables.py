"""Tables owned by this package. The core schema (and its ``user_version``) is never touched.

Two kinds of tables, kept apart on purpose:
- every table except ``case_timeline_recorded_values`` is *derived*: rebuilt from the collected case (and the
  dictionaries) on every build. The layout is in ``timeline_schema.py``.
- ``case_timeline_recorded_values`` is *recorded*: values read from documents by whoever fills the table later.
  A build never deletes or rewrites it. It is keyed by (case, variable, source row), which does not change
  between builds, so a recorded value survives any rebuild and is joined back onto its row when reading.

Only the current version is opened. The migrations from versions 1 to 15 left the code once every base had passed them (the real one reached
16 on 14/12/2026); a base still older is refused before any table is touched, and commit 653ba80 still migrates it.
"""

import sqlite3

from cade_case_store.errors import DatabaseSchemaError
from case_timeline_builder.storage.case_inputs import CASE_INPUTS_DDL
from case_timeline_builder.storage.participation_candidates import PARTICIPATION_CANDIDATES_DDL
from case_timeline_builder.storage.citation_schema import CITATION_TABLES_DDL, CITATION_VIEWS_DDL
from case_timeline_builder.storage.check_schema import CHECK_TABLES_DDL, CHECK_VIEWS_DDL
from case_timeline_builder.storage.derived_schema import DERIVED_TABLES_DDL, UNREAD_OBJECTS_DDL
from case_timeline_builder.storage.foreign_key_indexes import FOREIGN_KEY_INDEXES_DDL
from case_timeline_builder.storage.signature_schema import SIGNATURE_TABLES_DDL, SIGNATURE_VIEWS_DDL
from case_timeline_builder.storage.timeline_schema import TABLES_DDL, VIEWS_DDL

TIMELINE_SCHEMA_VERSION = 16


def ensure_timeline_tables(connection: sqlite3.Connection) -> None:
    """Create the tables; refuse, before creating anything, a database whose timeline tables carry another version."""
    connection.execute("CREATE TABLE IF NOT EXISTS case_timeline_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) STRICT")
    row = connection.execute("SELECT value FROM case_timeline_meta WHERE key = 'schema_version'").fetchone()
    if row is not None and row[0] != str(TIMELINE_SCHEMA_VERSION):
        raise DatabaseSchemaError(
            f"Tabelas da linha do tempo na versão {row[0]}; esperado {TIMELINE_SCHEMA_VERSION}. As migrações de versões anteriores saíram do código:"
            " migre a base com o commit 653ba80 (case-timeline-builder build) ou apague as tabelas derivadas e refaça o build. Os valores registrados"
            " (case_timeline_recorded_values) não são derivados: copie-os antes."
        )
    for ddl in (UNREAD_OBJECTS_DDL, TABLES_DDL, DERIVED_TABLES_DDL, CITATION_TABLES_DDL, CHECK_TABLES_DDL, CASE_INPUTS_DDL, PARTICIPATION_CANDIDATES_DDL, SIGNATURE_TABLES_DDL,
                FOREIGN_KEY_INDEXES_DDL, VIEWS_DDL, CHECK_VIEWS_DDL, CITATION_VIEWS_DDL, SIGNATURE_VIEWS_DDL):
        connection.executescript(ddl)
    if row is None:
        connection.execute("INSERT INTO case_timeline_meta (key, value) VALUES ('schema_version', ?)", (str(TIMELINE_SCHEMA_VERSION),))
