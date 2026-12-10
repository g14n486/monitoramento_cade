"""Versions of the dictionary in the database: every file as bytes with its hash, the build fingerprint, who, when, why, and what changed.

Own tables, own version (``dictionary_meta``), created only by the ``dict`` commands: opening the database for anything
else never adds durable tables to it. Nothing here is ever rewritten: a version is added, never edited.
"""

import hashlib
import sqlite3
from dataclasses import dataclass

from cade_case_store.database import database_transaction
from case_timeline_builder.dictionary_versions.entity_changes import EntityChange
from case_timeline_builder.dictionary_versions.snapshot import DictionarySnapshot

DICTIONARY_SCHEMA_VERSION = 1

_DDL = """
CREATE TABLE IF NOT EXISTS dictionary_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) STRICT;
CREATE TABLE IF NOT EXISTS dictionary_versions (
    version INTEGER PRIMARY KEY,
    created_at TEXT NOT NULL,
    author TEXT NOT NULL,
    message TEXT NOT NULL,
    content_sha256 TEXT NOT NULL,
    dictionaries_fingerprint TEXT NOT NULL,  -- the value case_timeline_builds.dictionaries_hash holds for a build that used this version
    git_commit TEXT NOT NULL DEFAULT '',
    git_dirty INTEGER NOT NULL DEFAULT 0 CHECK (git_dirty IN (0, 1)),  -- the dictionary folder differed from the commit when versioned
    origin TEXT NOT NULL CHECK (origin IN ('comando', 'git'))
) STRICT;
CREATE TABLE IF NOT EXISTS dictionary_version_files (
    version INTEGER NOT NULL REFERENCES dictionary_versions(version),
    file_name TEXT NOT NULL,
    content BLOB NOT NULL,
    sha256 TEXT NOT NULL,
    PRIMARY KEY (version, file_name)
) STRICT;
CREATE TABLE IF NOT EXISTS dictionary_changes (
    version INTEGER NOT NULL REFERENCES dictionary_versions(version),
    position INTEGER NOT NULL,
    entity TEXT NOT NULL,
    kind TEXT NOT NULL,
    change TEXT NOT NULL CHECK (change IN ('entidade_incluida', 'entidade_removida', 'termo_incluido', 'termo_removido')),
    term_kind TEXT NOT NULL CHECK (term_kind IN ('', 'apelido', 'dominio', 'pessoa')),
    value TEXT NOT NULL,
    origin TEXT NOT NULL CHECK (origin IN ('pessoa', 'ia')),
    evidence TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (version, position)
) STRICT;
"""


class DictionaryStoreVersionError(sqlite3.DatabaseError):
    """The version tables were written by another version of this code."""


@dataclass(frozen=True, slots=True)
class NewVersion:
    created_at: str
    author: str
    message: str
    dictionaries_fingerprint: str
    git_commit: str
    git_dirty: bool
    origin: str


def has_dictionary_tables(connection: sqlite3.Connection) -> bool:
    return connection.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'dictionary_versions'").fetchone() is not None


def ensure_dictionary_tables(connection: sqlite3.Connection) -> None:
    connection.executescript(_DDL)
    row = connection.execute("SELECT value FROM dictionary_meta WHERE key = 'schema_version'").fetchone()
    if row is None:
        connection.execute("INSERT INTO dictionary_meta (key, value) VALUES ('schema_version', ?)", (str(DICTIONARY_SCHEMA_VERSION),))
        connection.commit()
    elif row[0] != str(DICTIONARY_SCHEMA_VERSION):
        raise DictionaryStoreVersionError(f"Tabelas de versões do dicionário na versão {row[0]}; esperado {DICTIONARY_SCHEMA_VERSION}.")


def save_version(connection: sqlite3.Connection, version: NewVersion, snapshot: DictionarySnapshot, changes: list[EntityChange]) -> int:
    with database_transaction(connection):
        number = connection.execute("SELECT COALESCE(MAX(version), 0) + 1 FROM dictionary_versions").fetchone()[0]
        connection.execute("INSERT INTO dictionary_versions VALUES (?,?,?,?,?,?,?,?,?)",
                           (number, version.created_at, version.author, version.message, snapshot.content_sha256, version.dictionaries_fingerprint,
                            version.git_commit, int(version.git_dirty), version.origin))
        connection.executemany("INSERT INTO dictionary_version_files VALUES (?,?,?,?)",
                               [(number, name, content, hashlib.sha256(content).hexdigest()) for name, content in snapshot.files])
        connection.executemany("INSERT INTO dictionary_changes VALUES (?,?,?,?,?,?,?,?,?)",
                               [(number, position, c.entity, c.kind, c.change, c.term_kind, c.value, c.origin, c.evidence)
                                for position, c in enumerate(changes, start=1)])
    return number


def latest_version_number(connection: sqlite3.Connection) -> int | None:
    return connection.execute("SELECT MAX(version) FROM dictionary_versions").fetchone()[0]


def snapshot_of_version(connection: sqlite3.Connection, version: int) -> DictionarySnapshot:
    """The files of a version, each checked against the hash stored with it."""
    rows = connection.execute("SELECT file_name, content, sha256 FROM dictionary_version_files WHERE version = ? ORDER BY file_name", (version,)).fetchall()
    if not rows and connection.execute("SELECT 1 FROM dictionary_versions WHERE version = ?", (version,)).fetchone() is None:
        raise KeyError(f"Não há versão {version} do dicionário.")
    for name, content, sha256 in rows:
        if hashlib.sha256(content).hexdigest() != sha256:
            raise sqlite3.DatabaseError(f"O arquivo {name} da versão {version} não confere com o hash guardado.")
    return DictionarySnapshot(tuple((name, bytes(content)) for name, content, _ in rows))


def list_versions(connection: sqlite3.Connection) -> list[dict[str, object]]:
    rows = connection.execute("SELECT v.*, (SELECT COUNT(*) FROM dictionary_changes c WHERE c.version = v.version) AS changes FROM dictionary_versions v"
                              " ORDER BY v.version").fetchall()
    return [dict(row) for row in rows]


def changes_of_version(connection: sqlite3.Connection, version: int) -> list[dict[str, object]]:
    return [dict(row) for row in connection.execute("SELECT * FROM dictionary_changes WHERE version = ? ORDER BY position", (version,))]


def removed_terms(connection: sqlite3.Connection) -> set[tuple[str, str, str]]:
    """(entity, term kind or ``entidade``, value) of every removal ever versioned: a person took it out, so it is not suggested again.

    Only reads: a database where the dictionary was never versioned has no removals.
    """
    if not has_dictionary_tables(connection):
        return set()
    rows = connection.execute("SELECT entity, term_kind, value, change FROM dictionary_changes WHERE change IN ('entidade_removida', 'termo_removido')")
    return {(entity, term_kind, value) if change == "termo_removido" else (entity, "entidade", entity) for entity, term_kind, value, change in rows}
