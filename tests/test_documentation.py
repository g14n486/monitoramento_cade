import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGES = ROOT / "packages"
LINK = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")
COMMAND = re.compile(r'commands\.add_parser\("([a-z-]+)"')


def markdown_files() -> list[Path]:
    return [ROOT / "README.md", ROOT / "dict" / "README.md", *sorted((ROOT / "docs").rglob("*.md"))]


LIBRARIES = {"run-toolkit", "text-tools", "cade-case-store"}  # below every stage; architecture.md describes them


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
            "case-timeline-ai-filler": ROOT / "docs" / "case-timeline-ai-filler" / "README.md",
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


if __name__ == "__main__":
    unittest.main()
