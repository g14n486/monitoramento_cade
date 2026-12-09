import ast
import unittest
from pathlib import Path

PACKAGES_ROOT = Path(__file__).resolve().parent.parent / "packages"


class TestPackageBoundaries(unittest.TestCase):
    def test_packages_respect_unidirectional_dependencies(self) -> None:
        forbidden_by_package = {
            "cade-core": {"sei_collector", "dou_collector", "cade_collector", "case_timeline_builder"},
            "sei-collector": {"dou_collector", "cade_collector", "case_timeline_builder"},
            # The timeline builder only reads the database: no collector, no network.
            "case-timeline-builder": {"sei_collector", "dou_collector", "cade_collector", "requests", "httpx", "urllib", "http", "socket"},
        }
        for package_dir, forbidden_tops in forbidden_by_package.items():
            src_dir = PACKAGES_ROOT / package_dir / "src"
            self.assertTrue(src_dir.is_dir(), f"Missing src directory for {package_dir}")
            for py_file in src_dir.rglob("*.py"):
                tree = ast.parse(py_file.read_text(encoding="utf-8"))
                for node in ast.walk(tree):
                    if isinstance(node, ast.ImportFrom) and node.module:
                        top = node.module.split(".")[0]
                        self.assertNotIn(top, forbidden_tops, f"{py_file} must not import {node.module}")
                    elif isinstance(node, ast.Import):
                        for alias in node.names:
                            top = alias.name.split(".")[0]
                            self.assertNotIn(top, forbidden_tops, f"{py_file} must not import {alias.name}")

    def test_no_legacy_generic_or_old_packages_exist(self) -> None:
        existing = {p.name for p in PACKAGES_ROOT.iterdir() if p.is_dir()}
        self.assertEqual(existing, {"cade-core", "sei-collector", "case-timeline-builder"})

    def test_modules_stay_concise_and_modular(self) -> None:
        for py_file in PACKAGES_ROOT.glob("*/src/**/*.py"):
            line_count = len(py_file.read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(line_count, 260, f"{py_file} is too large ({line_count} lines)")
