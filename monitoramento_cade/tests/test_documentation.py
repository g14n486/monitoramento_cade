import re
import unittest
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGES = ROOT / "packages"
LINK = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")
COMMAND = re.compile(r'commands\.add_parser\("([a-z-]+)"')


def markdown_files() -> list[Path]:
    return [ROOT / "README.md", ROOT / "dict" / "README.md", *sorted((ROOT / "docs").rglob("*.md"))]


LIBRARIES = {"run-toolkit", "cade-text", "cade-case-store", "cade-dictionaries"}  # below every stage; architecture.md describes them

DOCS = ROOT / "docs"
DOCS_INDEX = DOCS / "README.md"
TREE_ITEM = re.compile(r"^(?P<indent> *)- \[[^\]]+\]\((?P<target>[^)#\s]+\.md)\)")
BREADCRUMB_START = "[Documentação]("
UNLINKED_PAGE = re.compile(r"`([\w./-]+\.md)`")


def documentation_tree() -> dict[Path, Path]:
    """Each page and its parent, read from the nested list of ``docs/README.md``: the nearest linked item above it, or the index."""
    parents: dict[Path, Path] = {}
    ancestors: list[tuple[int, Path]] = []
    for line in DOCS_INDEX.read_text(encoding="utf-8").splitlines():
        item = TREE_ITEM.match(line)
        if not item:
            continue
        depth, page = len(item["indent"]), (DOCS / item["target"]).resolve()
        ancestors = [(d, a) for d, a in ancestors if d < depth]
        parents[page] = ancestors[-1][1] if ancestors else DOCS_INDEX.resolve()
        ancestors.append((depth, page))
    return parents


def breadcrumb(page: Path) -> str:
    """The first line that is neither blank nor the generated-file comment."""
    return next(line for line in page.read_text(encoding="utf-8").splitlines() if line.strip() and not line.startswith("<!--"))


@cache  # an index page is the parent of many; resolving its links is slow on a Windows mount (WSL)
def linked_pages(page: Path) -> frozenset[Path]:
    return frozenset((page.parent / target).resolve() for target in LINK.findall(page.read_text(encoding="utf-8")) if "://" not in target)


class DocumentationTests(unittest.TestCase):
    def test_every_relative_link_points_to_an_existing_file(self) -> None:
        for document in markdown_files():
            for target in LINK.findall(document.read_text(encoding="utf-8")):
                if "://" in target or target.startswith("mailto:"):
                    continue
                with self.subTest(document=document.relative_to(ROOT).as_posix(), link=target):
                    self.assertTrue((document.parent / target).exists())

    def test_every_command_of_the_timeline_clis_is_described_in_its_documentation(self) -> None:
        documented = {
            "case-timeline-builder": ROOT / "docs" / "case-timeline-builder" / "README.md",
            "case-ai-packs": ROOT / "docs" / "case-ai-packs" / "README.md",
        }
        for package, readme in documented.items():
            source = (PACKAGES / package / "src" / package.replace("-", "_") / "cli.py").read_text(encoding="utf-8")
            text = readme.read_text(encoding="utf-8")
            for command in COMMAND.findall(source):
                with self.subTest(package=package, command=command):
                    self.assertRegex(text, rf"{re.escape(package)} {re.escape(command)}\b|`{re.escape(command)}`")

    def test_the_methodology_names_every_stage_package(self) -> None:
        text = (ROOT / "docs" / "methodology.md").read_text(encoding="utf-8")
        for package in sorted(p.name for p in PACKAGES.iterdir() if p.is_dir() and p.name not in LIBRARIES):
            with self.subTest(package=package):
                self.assertIn(f"`{package}`", text)



class DocumentationTreeTests(unittest.TestCase):
    """The documentation is one tree: the index lists every page, nested under its parent, and every page leads back up."""

    def test_every_page_is_in_the_tree_of_the_index(self) -> None:
        pages = {page.resolve() for page in DOCS.rglob("*.md")} - {DOCS_INDEX.resolve()}
        self.assertEqual(sorted(p.relative_to(DOCS).as_posix() for p in pages - set(documentation_tree())), [])

    def test_every_page_opens_with_a_breadcrumb_from_the_index_to_its_parent(self) -> None:
        for page, parent in documentation_tree().items():
            with self.subTest(page=page.relative_to(DOCS).as_posix()):
                line = breadcrumb(page)
                self.assertTrue(line.startswith(BREADCRUMB_START), line)
                links = [(page.parent / target).resolve() for target in LINK.findall(line)]
                self.assertEqual((links[0], links[-1]), (DOCS_INDEX.resolve(), parent))

    def test_every_parent_links_to_each_of_its_pages(self) -> None:
        for page, parent in documentation_tree().items():
            with self.subTest(page=page.relative_to(DOCS).as_posix()):
                self.assertIn(page, linked_pages(parent))

    def test_a_page_named_in_the_text_is_a_link_not_a_bare_name(self) -> None:
        existing = {page.resolve() for page in DOCS.rglob("*.md")}
        for page in DOCS.rglob("*.md"):
            for name in UNLINKED_PAGE.findall(page.read_text(encoding="utf-8")):
                with self.subTest(page=page.relative_to(DOCS).as_posix(), name=name):
                    self.assertNotIn((page.parent / name).resolve(), existing)
                    self.assertNotIn((DOCS / name).resolve(), existing)


if __name__ == "__main__":
    unittest.main()
