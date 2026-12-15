"""Everything the code needs comes with ``uv sync --locked --all-packages``: a program outside Python is named here, with its reason.

A program installed by hand (``pacman``, ``apt``, ``brew``) makes the code run on one machine only. The only programs allowed
are below, each documented in the installation section of the README; the test fails when the code starts calling another.
"""

import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE_SOURCES = sorted((ROOT / "packages").glob("*/src"))
SUBPROCESS_CALLS = {"run", "Popen", "check_output", "check_call", "call"}

ALLOWED_PROGRAMS = {
    "git": "proveniência: o commit que gerou cada linha; sem git, a versão fica desconhecida e nada quebra",
    "claude": "o acesso ao modelo é externo por natureza; só o case-timeline-ai-runner o chama, e rodar é decisão do dono",
    "pdftotext": "dívida: leitura de PDF fora do Python, a substituir pelo pypdfium2 (já declarado)",
}


def programs_called(source: Path) -> set[str]:
    """First element of a list of strings passed to ``subprocess``, or returned by a function of a module that imports it."""
    tree = ast.parse(source.read_text(encoding="utf-8"))
    if not any(isinstance(node, (ast.Import, ast.ImportFrom)) and "subprocess" in ast.dump(node) for node in ast.walk(tree)):
        return set()
    candidates = [node.args[0] for node in ast.walk(tree) if isinstance(node, ast.Call) and node.args
                  and isinstance(node.func, ast.Attribute) and node.func.attr in SUBPROCESS_CALLS]
    candidates += [node.value for node in ast.walk(tree) if isinstance(node, ast.Return) and node.value is not None]
    return {first.value for node in candidates if isinstance(node, ast.List) and node.elts
            and isinstance(first := node.elts[0], ast.Constant) and isinstance(first.value, str)}


class ExternalProgramTests(unittest.TestCase):
    def test_the_code_calls_no_program_beyond_the_ones_allowed(self) -> None:
        called = {program for sources in PACKAGE_SOURCES for path in sources.rglob("*.py") for program in programs_called(path)}
        self.assertEqual(sorted(called - set(ALLOWED_PROGRAMS)), [])
        self.assertTrue(called, "the scan found no program at all: it no longer reads the code")

    def test_every_allowed_program_is_explained_where_the_installation_is(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        installation = readme.split("## Instalação", 1)[1].split("\n## ", 1)[0]
        for program in ALLOWED_PROGRAMS:
            with self.subTest(program=program):
                self.assertIn(f"`{program}`", installation)

    def test_no_document_asks_to_install_a_system_package(self) -> None:
        for page in [ROOT / "README.md", *(ROOT / "docs").rglob("*.md")]:
            text = page.read_text(encoding="utf-8")
            with self.subTest(page=page.relative_to(ROOT).as_posix()):
                self.assertNotRegex(text, r"\b(pacman|apt(-get)?|brew|dnf|yum) (-S|install)\b")


if __name__ == "__main__":
    unittest.main()
