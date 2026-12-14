"""Tables owned by this package. The core schema (and its ``user_version``) is never touched.

Two kinds of tables, kept apart on purpose:
- every table except ``case_timeline_recorded_values`` is *derived*: rebuilt from the collected case (and the
  dictionaries) on every build. The layout is in ``timeline_schema.py``.
- ``case_timeline_recorded_values`` is *recorded*: values read from documents by whoever fills the table later.
  A build never deletes or rewrites it. It is keyed by (case, variable, source row), which does not change
  between builds, so a recorded value survives any rebuild and is joined back onto its row when reading.
"""

import sqlite3

from cade_case_store.errors import DatabaseSchemaError
from case_timeline_builder.storage.case_inputs import CASE_INPUTS_DDL
from case_timeline_builder.storage.participation_candidates import PARTICIPATION_CANDIDATES_DDL
from case_timeline_builder.storage.citation_schema import CITATION_TABLES_DDL, CITATION_VIEWS_DDL
from case_timeline_builder.storage.check_schema import CHECK_TABLES_DDL, CHECK_VIEWS_DDL
from case_timeline_builder.storage.dashboard_schema import DASHBOARD_TABLES_DDL, DASHBOARD_VIEWS_DDL
from case_timeline_builder.storage.foreign_key_indexes import FOREIGN_KEY_INDEXES_DDL
from case_timeline_builder.storage.signature_schema import SIGNATURE_TABLES_DDL, SIGNATURE_VIEWS_DDL
from case_timeline_builder.storage.timeline_schema import AUTHOR_ROLES_SQL, TABLES_DDL, VIEWS_DDL

TIMELINE_SCHEMA_VERSION = 16


def ensure_timeline_tables(connection: sqlite3.Connection) -> None:
    """Create the tables; refuse a database whose timeline tables carry another version."""
    connection.execute("CREATE TABLE IF NOT EXISTS case_timeline_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) STRICT")
    _upgrade_older_versions(connection)
    _add_build_provenance_columns(connection)
    _add_version_13_columns(connection)
    _add_version_14_columns(connection)
    connection.executescript(TABLES_DDL)
    connection.executescript(DASHBOARD_TABLES_DDL)
    connection.executescript(CITATION_TABLES_DDL)
    connection.executescript(CHECK_TABLES_DDL)
    connection.executescript(CASE_INPUTS_DDL)
    connection.executescript(PARTICIPATION_CANDIDATES_DDL)
    connection.executescript(SIGNATURE_TABLES_DDL)
    connection.executescript(FOREIGN_KEY_INDEXES_DDL)
    connection.executescript(VIEWS_DDL)
    connection.executescript(CHECK_VIEWS_DDL)
    connection.executescript(CITATION_VIEWS_DDL)
    connection.executescript(SIGNATURE_VIEWS_DDL)
    _recreate_dashboard_views(connection)
    row = connection.execute("SELECT value FROM case_timeline_meta WHERE key = 'schema_version'").fetchone()
    if row is None:
        connection.execute("INSERT INTO case_timeline_meta (key, value) VALUES ('schema_version', ?)", (str(TIMELINE_SCHEMA_VERSION),))
    elif row[0] != str(TIMELINE_SCHEMA_VERSION):
        raise DatabaseSchemaError(
            f"Tabelas da linha do tempo na versão {row[0]}; esperado {TIMELINE_SCHEMA_VERSION}. "
            "As linhas derivadas podem ser apagadas e reconstruídas; os valores registrados (case_timeline_recorded_values) devem ser migrados."
        )


# Children first. Tables of earlier versions with another shape; version 5 adds the events table and replaces the rite-signals view.
_DERIVED_TABLES_BEFORE_VERSION_5 = ("case_timeline_events", "case_timeline_observation_candidates", "case_timeline_participations", "case_timeline_observations",
                                    "case_timeline_document_texts", "case_timeline_parties", "case_timeline_documents", "case_timeline_entities")
_VIEWS_BEFORE_VERSION_5 = ("v_case_timeline_rite_signals",)
_DERIVED_TABLES_RESHAPED_AFTER_VERSION_7 = ("case_timeline_case_summary", "case_timeline_state_intervals")


def _add_author_role_column(connection: sqlite3.Connection) -> None:
    """Version 10 gives every document an author role; older rows keep 'desconhecido' until the next build."""
    columns = {r[1] for r in connection.execute("PRAGMA table_info(case_timeline_documents)")}
    if columns and "author_role" not in columns:
        connection.execute(f"ALTER TABLE case_timeline_documents ADD COLUMN author_role TEXT NOT NULL DEFAULT 'desconhecido' CHECK (author_role IN ({AUTHOR_ROLES_SQL}))")


def _add_build_provenance_columns(connection: sqlite3.Connection) -> None:
    """Version 12 records which code ran each build; older builds keep an empty commit (unknown), never a guess."""
    columns = {r[1] for r in connection.execute("PRAGMA table_info(case_timeline_builds)")}
    if not columns:
        return
    if "git_commit" not in columns:
        connection.execute("ALTER TABLE case_timeline_builds ADD COLUMN git_commit TEXT NOT NULL DEFAULT ''")
    if "code_modified" not in columns:
        connection.execute("ALTER TABLE case_timeline_builds ADD COLUMN code_modified INTEGER NOT NULL DEFAULT 0 CHECK (code_modified IN (0, 1))")


def _add_version_13_columns(connection: sqlite3.Connection) -> None:
    """Version 13 gives each party a spelling-independent key and each document the extractor of its text; older rows keep them empty until the next build."""
    for table, column in (("case_timeline_parties", "name_key"), ("case_timeline_documents", "text_extractor")):
        columns = {r[1] for r in connection.execute(f"PRAGMA table_info({table})")}
        if columns and column not in columns:
            connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} TEXT NOT NULL DEFAULT ''")


def _add_version_14_columns(connection: sqlite3.Connection) -> None:
    """Version 14 names each event and observation across builds (the checks table is created with the others); older rows get the key at the next build."""
    for table, column in (("case_timeline_events", "event_key"), ("case_timeline_observations", "observation_key")):
        columns = {r[1] for r in connection.execute(f"PRAGMA table_info({table})")}
        if columns and column not in columns:
            connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} TEXT NOT NULL DEFAULT ''")


def _upgrade_older_versions(connection: sqlite3.Connection) -> None:
    """Versions 1 to 4 kept derived tables with another shape: drop and recreate them. Recorded values are untouched."""
    row = connection.execute("SELECT value FROM case_timeline_meta WHERE key = 'schema_version'").fetchone()
    # 11 adds citation mentions; 12 two columns of the builds; 13 two columns (party key, text extractor); 14 item keys and checks; 15 signatures;
    # 16 stores the builder's values in Portuguese
    if row is not None and row[0] in ("10", "11", "12", "13", "14", "15"):
        connection.execute("DROP TABLE IF EXISTS case_timeline_case_summary")  # 15 widens its CHECK on the class (TCC); derived, rebuilt by the next build
        connection.execute("DROP TABLE IF EXISTS case_timeline_entries")  # 16 renames the statuses its CHECK allows; derived
        if connection.execute("SELECT 1 FROM sqlite_master WHERE name = 'case_timeline_case_inputs'").fetchone():
            connection.execute("DELETE FROM case_timeline_case_inputs")  # every case is built again, so no row keeps an English value
        connection.execute("UPDATE case_timeline_meta SET value = ? WHERE key = 'schema_version'", (str(TIMELINE_SCHEMA_VERSION),))
        return
    if row is not None and row[0] == "9":  # 10 only adds a column to the documents
        _add_author_role_column(connection)
        connection.execute("UPDATE case_timeline_meta SET value = ? WHERE key = 'schema_version'", (str(TIMELINE_SCHEMA_VERSION),))
        return
    if row is not None and row[0] in ("5", "6", "7", "8"):  # 6 and 7 only add tables and views; 8 and 9 reshape derived tables: rebuilt by the next build
        _add_author_role_column(connection)
        for table in _DERIVED_TABLES_RESHAPED_AFTER_VERSION_7:
            connection.execute(f"DROP TABLE IF EXISTS {table}")
        connection.execute("UPDATE case_timeline_meta SET value = ? WHERE key = 'schema_version'", (str(TIMELINE_SCHEMA_VERSION),))
        return
    if row is None or row[0] == str(TIMELINE_SCHEMA_VERSION) or row[0] not in ("1", "2", "3", "4"):
        return
    connection.execute("PRAGMA foreign_keys = OFF")
    for view in _VIEWS_BEFORE_VERSION_5:
        connection.execute(f"DROP VIEW IF EXISTS {view}")
    for table in _DERIVED_TABLES_BEFORE_VERSION_5:
        connection.execute(f"DROP TABLE IF EXISTS {table}")
    columns = {r[1] for r in connection.execute("PRAGMA table_info(case_timeline_builds)")}
    if columns and "dictionaries_hash" not in columns:
        connection.execute("ALTER TABLE case_timeline_builds ADD COLUMN dictionaries_hash TEXT NOT NULL DEFAULT ''")
    connection.execute("UPDATE case_timeline_meta SET value = ? WHERE key = 'schema_version'", (str(TIMELINE_SCHEMA_VERSION),))
    connection.execute("PRAGMA foreign_keys = ON")


def _recreate_dashboard_views(connection: sqlite3.Connection) -> None:
    """Views hold no data, so a changed definition replaces the old one instead of lingering behind ``IF NOT EXISTS``."""
    for (name,) in connection.execute("SELECT name FROM sqlite_master WHERE type = 'view' AND name LIKE 'v_dash_%'").fetchall():
        connection.execute(f'DROP VIEW "{name}"')
    connection.executescript(DASHBOARD_VIEWS_DDL)
