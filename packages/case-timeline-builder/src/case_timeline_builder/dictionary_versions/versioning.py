"""Versioning the dictionary on command: the CSV in ``dict/`` stays the only source people edit; the database keeps each version.

- ``version_dictionary``: a new version, with what changed since the last one; refused when nothing changed or the files are invalid.
- ``dictionary_status``: the latest version and what the files changed since.
- ``restore_dictionary``: write a version back, byte for byte, checked by hash; unversioned edits are kept unless overwriting is asked.
- ``rebuild_history_from_git``: when the database was lost, each commit that touched ``dict/`` becomes a version, oldest first.
"""

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from run_toolkit.exceptions import CadeError
from case_timeline_builder.dictionary_versions.entity_changes import EntityChange, entity_changes
from case_timeline_builder.dictionary_versions.origins import with_origins
from case_timeline_builder.dictionary_versions.git_history import dictionary_commits, dictionary_git_state, snapshot_at
from case_timeline_builder.dictionary_versions.snapshot import EMPTY_SNAPSHOT, DictionarySnapshot, dictionaries_of, take_snapshot, write_snapshot
from case_timeline_builder.dictionary_versions.version_store import (NewVersion, latest_version_number, list_versions, save_version,
                                                                     snapshot_of_version)
from case_timeline_builder.domain.dictionaries import Dictionaries, load_dictionaries

FROM_A_COMMAND, FROM_GIT = "comando", "git"


class DictionaryVersionError(CadeError):
    """A versioning command cannot do what was asked; the message says why and what to do."""


@dataclass(frozen=True, slots=True)
class VersionSummary:
    version: int
    changes: list[EntityChange]
    files: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {"versao": self.version, "arquivos": list(self.files), "mudancas": [_change_dict(c) for c in self.changes]}


def version_dictionary(connection: sqlite3.Connection, dict_dir: Path, *, author: str, message: str) -> VersionSummary:
    if not author.strip() or not message.strip():
        raise DictionaryVersionError("Informe quem versiona (--autor) e por quê (--mensagem).")
    dictionaries = load_dictionaries(dict_dir)  # an invalid dictionary is never versioned
    snapshot, latest = take_snapshot(dict_dir), latest_version_number(connection)
    previous = snapshot_of_version(connection, latest) if latest else EMPTY_SNAPSHOT
    if latest and previous.content_sha256 == snapshot.content_sha256:
        raise DictionaryVersionError(f"O dicionário é o mesmo da versão {latest}: nada mudou, nada a versionar.")
    changes = with_origins(entity_changes(dictionaries_of(previous).entities, dictionaries.entities), previous, snapshot)
    commit, dirty = dictionary_git_state(dict_dir)
    number = save_version(connection, NewVersion(_now(), author.strip(), message.strip(), dictionaries.fingerprint, commit, dirty, FROM_A_COMMAND),
                          snapshot, changes)
    return VersionSummary(number, changes, snapshot.names)


def dictionary_status(connection: sqlite3.Connection, dict_dir: Path) -> dict[str, object]:
    latest = latest_version_number(connection)
    current = take_snapshot(dict_dir)
    versioned = snapshot_of_version(connection, latest) if latest else EMPTY_SNAPSHOT
    return {"versao_vigente": latest, "igual_a_versao": bool(latest) and versioned.content_sha256 == current.content_sha256,
            "arquivos_alterados": _changed_files(versioned, current),
            "mudancas_nao_versionadas": [_change_dict(c) for c in entity_changes(dictionaries_of(versioned).entities, load_dictionaries(dict_dir).entities)]}


def restore_dictionary(connection: sqlite3.Connection, dict_dir: Path, *, version: int | None = None, overwrite: bool = False) -> dict[str, object]:
    latest = latest_version_number(connection)
    if latest is None:
        raise DictionaryVersionError("Não há versão do dicionário na base; para recuperar do git, use 'dict rebuild-history'.")
    wanted = version or latest
    snapshot = snapshot_of_version(connection, wanted)
    edited = [name for name in _changed_files(snapshot_of_version(connection, latest), take_snapshot(dict_dir)) if (dict_dir / name).exists()]
    if edited and not overwrite:
        raise DictionaryVersionError(f"Há edições não versionadas em {', '.join(edited)}; versione antes ou peça para sobrescrever (--sobrescrever).")
    dict_dir.mkdir(parents=True, exist_ok=True)
    write_snapshot(snapshot, dict_dir)
    written = DictionarySnapshot(tuple((name, (dict_dir / name).read_bytes()) for name in snapshot.names))
    if written.content_sha256 != snapshot.content_sha256:
        raise DictionaryVersionError(f"Os arquivos escritos não conferem com a versão {wanted}; nada foi dado como restaurado.")
    return {"versao": wanted, "arquivos": list(snapshot.names), "hash": snapshot.content_sha256}


def load_version_dictionaries(connection: sqlite3.Connection, version: int) -> Dictionaries:
    """The dictionaries of a stored version, for a build that must use exactly that version."""
    return dictionaries_of(snapshot_of_version(connection, version))


def rebuild_history_from_git(connection: sqlite3.Connection, dict_dir: Path) -> dict[str, object]:
    if list_versions(connection):
        raise DictionaryVersionError("A base já tem versões do dicionário; a reconstrução a partir do git só é feita numa base sem nenhuma.")
    commits = dictionary_commits(dict_dir)
    if not commits:
        raise DictionaryVersionError(f"O git não tem commits que tocaram {dict_dir}.")
    previous, unreadable = EMPTY_SNAPSHOT, []
    for commit in commits:
        snapshot = snapshot_at(dict_dir, commit.commit)
        if snapshot.content_sha256 == previous.content_sha256:
            continue
        try:
            dictionaries = dictionaries_of(snapshot)
            changes = with_origins(entity_changes(dictionaries_of(previous).entities, dictionaries.entities), previous, snapshot)
        except CadeError:  # an old commit with a mistake in a CSV is kept as a version, without its changes
            dictionaries, changes = Dictionaries(), []
            unreadable.append(commit.commit)
        save_version(connection, NewVersion(commit.date, commit.author, commit.message, dictionaries.fingerprint, commit.commit, False, FROM_GIT),
                     snapshot, changes)
        previous = snapshot
    return {"versoes": len(list_versions(connection)), "commits_com_dicionario_invalido": unreadable}


def _changed_files(before: DictionarySnapshot, after: DictionarySnapshot) -> list[str]:
    old, new = dict(before.files), dict(after.files)
    return sorted(name for name in old.keys() | new.keys() if old.get(name) != new.get(name))


def _change_dict(change: EntityChange) -> dict[str, object]:
    return {"entidade": change.entity, "tipo": change.kind, "mudanca": change.change, "tipo_termo": change.term_kind, "valor": change.value,
            "origem": change.origin, "prova": change.evidence}


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")
