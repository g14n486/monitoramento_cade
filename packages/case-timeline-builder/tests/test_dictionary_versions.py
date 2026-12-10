import subprocess
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from cade_case_store.database import open_database
from case_timeline_builder.dictionary_versions.git_history import DictionaryGitError, snapshot_at
from case_timeline_builder.dictionary_versions.version_store import ensure_dictionary_tables, list_versions
from case_timeline_builder.dictionary_versions.versioning import (DictionaryVersionError, dictionary_status, load_version_dictionaries,
                                                                 rebuild_history_from_git, restore_dictionary, version_dictionary)
from case_timeline_builder.domain.dictionaries import DictionaryError, load_dictionaries
from case_timeline_builder.storage.timeline_tables import ensure_timeline_tables

CONSULTANCIES = "nome;apelidos;dominios;pessoas\nLCA Consultores;LCA;lcaconsultores.com.br;Bernard Appy\n"
WITH_A_NEW_PERSON = "nome;apelidos;dominios;pessoas\nLCA Consultores;LCA;lcaconsultores.com.br;Bernard Appy|Fernando Camargo\n"


class DictionaryVersionTestCase(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.dict_dir = self.root / "dict"
        self.dict_dir.mkdir()
        self.write("consultorias_economicas.csv", CONSULTANCIES)
        self.connection = open_database(self.root / "cade.sqlite3")
        self.addCleanup(self.connection.close)
        ensure_dictionary_tables(self.connection)

    def write(self, name: str, content: str) -> None:
        (self.dict_dir / name).write_text(content, encoding="utf-8")

    def version(self, message: str = "primeira versão"):
        return version_dictionary(self.connection, self.dict_dir, author="ana", message=message)


class VersioningTests(DictionaryVersionTestCase):
    def test_a_version_keeps_every_file_and_the_fingerprint_a_build_records(self) -> None:
        summary = self.version()
        (version,) = list_versions(self.connection)
        self.assertEqual((summary.version, version["version"], version["author"], version["message"]), (1, 1, "ana", "primeira versão"))
        self.assertEqual(version["dictionaries_fingerprint"], load_dictionaries(self.dict_dir).fingerprint)

    def test_the_status_names_what_changed_since_the_last_version(self) -> None:
        self.version()
        self.assertEqual(dictionary_status(self.connection, self.dict_dir)["mudancas_nao_versionadas"], [])
        self.write("consultorias_economicas.csv", WITH_A_NEW_PERSON)
        (change,) = dictionary_status(self.connection, self.dict_dir)["mudancas_nao_versionadas"]
        self.assertEqual((change["entidade"], change["mudanca"], change["tipo_termo"], change["valor"]),
                         ("LCA Consultores", "termo_incluido", "pessoa", "Fernando Camargo"))

    def test_a_new_version_records_its_changes_and_who_made_them(self) -> None:
        self.version()
        self.write("consultorias_economicas.csv", WITH_A_NEW_PERSON)
        summary = self.version("acrescenta Fernando Camargo")
        self.assertEqual([(c.change, c.value, c.origin) for c in summary.changes], [("termo_incluido", "Fernando Camargo", "pessoa")])

    def test_nothing_to_version_and_an_invalid_dictionary_are_refused(self) -> None:
        self.version()
        with self.assertRaisesRegex(DictionaryVersionError, "nada mudou"):
            self.version("de novo")
        self.write("consultorias_economicas.csv", "nome;apelidos;dominios;pessoas\nLCA;;;Appy\n")
        with self.assertRaises(DictionaryError):
            self.version("pessoa sem sobrenome")

    def test_the_timeline_tables_do_not_create_the_version_tables(self) -> None:
        with closing(open_database(self.root / "outra.sqlite3")) as other:
            ensure_timeline_tables(other)
            tables = {r[0] for r in other.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        self.assertFalse({t for t in tables if t.startswith("dictionary_")})

    def test_a_build_can_read_an_older_version(self) -> None:
        self.version()
        self.write("consultorias_economicas.csv", WITH_A_NEW_PERSON)
        self.version("segunda")
        (entity,) = load_version_dictionaries(self.connection, 1).entities
        self.assertEqual(entity.people, ("Bernard Appy",))


class RestoreTests(DictionaryVersionTestCase):
    def test_a_deleted_file_comes_back_byte_for_byte(self) -> None:
        self.version()
        original = (self.dict_dir / "consultorias_economicas.csv").read_bytes()
        (self.dict_dir / "consultorias_economicas.csv").unlink()
        restored = restore_dictionary(self.connection, self.dict_dir)
        self.assertEqual(((self.dict_dir / "consultorias_economicas.csv").read_bytes(), restored["versao"]), (original, 1))

    def test_unversioned_edits_are_not_overwritten_without_asking(self) -> None:
        self.version()
        self.write("consultorias_economicas.csv", WITH_A_NEW_PERSON)
        with self.assertRaisesRegex(DictionaryVersionError, "não versionadas"):
            restore_dictionary(self.connection, self.dict_dir)
        restore_dictionary(self.connection, self.dict_dir, overwrite=True)
        self.assertEqual((self.dict_dir / "consultorias_economicas.csv").read_text(encoding="utf-8"), CONSULTANCIES)

    def test_an_older_version_can_be_restored_by_number(self) -> None:
        self.version()
        self.write("consultorias_economicas.csv", WITH_A_NEW_PERSON)
        self.version("segunda")
        restore_dictionary(self.connection, self.dict_dir, version=1)
        self.assertEqual((self.dict_dir / "consultorias_economicas.csv").read_text(encoding="utf-8"), CONSULTANCIES)


class GitHistoryTests(DictionaryVersionTestCase):
    def git(self, *arguments: str) -> None:
        subprocess.run(["git", "-C", str(self.root), *arguments], check=True, capture_output=True)

    def commit_dictionary(self, content: str, message: str) -> None:
        self.write("consultorias_economicas.csv", content)
        self.git("add", "dict")
        self.git("-c", "user.name=Ana", "-c", "user.email=ana@example.org", "commit", "-q", "-m", message)

    def test_each_commit_that_touched_the_dictionary_becomes_a_version_in_order(self) -> None:
        self.git("init", "-q")
        self.commit_dictionary(CONSULTANCIES, "dicionário inicial")
        self.commit_dictionary(WITH_A_NEW_PERSON, "acrescenta Fernando")
        rebuilt = rebuild_history_from_git(self.connection, self.dict_dir)
        versions = list_versions(self.connection)
        self.assertEqual((rebuilt["versoes"], [v["message"] for v in versions]), (2, ["dicionário inicial", "acrescenta Fernando"]))
        self.assertEqual({v["author"] for v in versions}, {"Ana"})
        self.assertTrue(all(v["git_commit"] for v in versions))

    def test_a_rebuilt_version_holds_the_committed_bytes(self) -> None:
        self.git("init", "-q")
        self.commit_dictionary(CONSULTANCIES, "dicionário inicial")
        rebuild_history_from_git(self.connection, self.dict_dir)
        self.assertEqual(dictionary_status(self.connection, self.dict_dir)["arquivos_alterados"], [])

    def test_a_file_git_cannot_show_is_an_error_not_an_empty_file(self) -> None:
        self.git("init", "-q")
        self.commit_dictionary(CONSULTANCIES, "dicionário inicial")
        with self.assertRaises(DictionaryGitError):
            snapshot_at(self.dict_dir, "0" * 40)

    def test_the_history_is_rebuilt_only_into_an_empty_store(self) -> None:
        self.git("init", "-q")
        self.commit_dictionary(CONSULTANCIES, "dicionário inicial")
        self.version()
        with self.assertRaisesRegex(DictionaryVersionError, "já tem versões"):
            rebuild_history_from_git(self.connection, self.dict_dir)


if __name__ == "__main__":
    unittest.main()
