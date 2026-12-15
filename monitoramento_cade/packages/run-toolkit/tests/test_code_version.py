import subprocess
import tempfile
import unittest
from pathlib import Path

from run_toolkit.code_version import CodeVersion, current_code_version

_GIT_IDENTITY = ("-c", "user.name=teste", "-c", "user.email=teste@example.invalid")


def _git(repository: Path, *arguments: str) -> None:
    subprocess.run(["git", *_GIT_IDENTITY, *arguments], cwd=repository, check=True, capture_output=True)


def _repository_with_one_commit(directory: str) -> Path:
    repository = Path(directory)
    (repository / "packages").mkdir()
    (repository / "packages" / "modulo.py").write_text("x = 1\n", encoding="utf-8")
    _git(repository, "init", "--quiet")
    _git(repository, "add", ".")
    _git(repository, "commit", "--quiet", "-m", "primeiro")
    return repository


class CodeVersionTests(unittest.TestCase):
    def test_a_clean_checkout_gives_the_commit_and_no_modification(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            version = current_code_version(_repository_with_one_commit(directory) / "packages")
        self.assertEqual((len(version.git_commit), version.modified), (40, False))

    def test_an_edited_source_file_marks_the_code_as_modified(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = _repository_with_one_commit(directory)
            (repository / "packages" / "modulo.py").write_text("x = 2\n", encoding="utf-8")
            self.assertTrue(current_code_version(repository / "packages").modified)

    def test_a_new_source_file_also_marks_the_code_as_modified(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = _repository_with_one_commit(directory)
            (repository / "packages" / "novo.py").write_text("y = 1\n", encoding="utf-8")
            self.assertTrue(current_code_version(repository / "packages").modified)

    def test_a_file_outside_the_code_does_not_mark_it_as_modified(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = _repository_with_one_commit(directory)
            (repository / "rascunho.html").write_text("<p>solto</p>", encoding="utf-8")
            self.assertFalse(current_code_version(repository / "packages").modified)

    def test_outside_a_git_checkout_the_version_is_empty_and_nothing_fails(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(current_code_version(Path(directory)), CodeVersion())


if __name__ == "__main__":
    unittest.main()
