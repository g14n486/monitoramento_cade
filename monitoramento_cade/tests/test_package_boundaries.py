import ast
import unittest
from pathlib import Path

PACKAGES_ROOT = Path(__file__).resolve().parent.parent / "packages"


class TestPackageBoundaries(unittest.TestCase):
    def test_packages_respect_unidirectional_dependencies(self) -> None:
        stages = {"sei_collector", "case_timeline_builder", "case_timeline_ai_filler", "case_timeline_ai_runner", "case_consolidation"}
        network = {"requests", "httpx", "urllib", "http", "socket"}
        forbidden_by_package = {
            # The four libraries sit below every stage; run-toolkit and cade-text depend on no other project package.
            "run-toolkit": stages | {"cade_case_store", "cade_text", "cade_dictionaries"},
            "cade-text": stages | {"cade_case_store", "run_toolkit", "cade_dictionaries"},
            "cade-case-store": stages | {"cade_text", "cade_dictionaries"},
            "cade-dictionaries": stages | network,
            "sei-collector": stages - {"sei_collector"},
            # The timeline builder only reads the database: no collector, no network.
            "case-timeline-builder": {"sei_collector", "case_timeline_ai_filler"} | network,
            # The step that prepares questions for a model never talks to one: exchange is by files; no collector, no network.
            "case-timeline-ai-filler": {"sei_collector"} | network | {"anthropic", "openai"},
            # The runner only exchanges files with the filler and calls the model through the Claude Code CLI: no database, no stage.
            # It may read config.toml through run-toolkit (paths, log, [ai_runner]), which touches no database either.
            "case-timeline-ai-runner": (stages - {"case_timeline_ai_runner"}) | {"cade_case_store", "cade_text", "sqlite3"} | network,
            # The consolidation reads the builder's and the filler's tables by SQL, never their code: the tables are the contract between stages.
            "case-consolidation": (stages - {"case_consolidation"}) | {"cade_text"} | network,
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

    def test_the_filler_uses_the_builder_only_through_its_vocabulary_and_its_tables(self) -> None:
        """The filler reads the builder's rows and records a value a person confirmed, as the builder's ``record`` does; text and
        dictionaries come from the libraries. Anything else of the builder (rules, extraction, analysis) stays out of the filler."""
        allowed = {"case_timeline_builder.storage.timeline_tables", "case_timeline_builder.storage.entry_storage",
                   "case_timeline_builder.storage.extraction_storage", "case_timeline_builder.events.state_as_of",
                   "case_timeline_builder.extraction.third_parties.mention_roles"}
        for py_file in (PACKAGES_ROOT / "case-timeline-ai-filler" / "src").rglob("*.py"):
            for node in ast.walk(ast.parse(py_file.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("case_timeline_builder"):
                    used = node.module
                    self.assertTrue(used.startswith("case_timeline_builder.domain.") or used in allowed, f"{py_file.name} imports {used}")

    def test_timeline_builder_folders_only_import_the_ones_below_them(self) -> None:
        tiers = ["domain", "triggers", "entries", "extraction", "events", "analysis", "storage", "audit"]
        root = PACKAGES_ROOT / "case-timeline-builder" / "src" / "case_timeline_builder"
        for py_file in root.rglob("*.py"):
            relative = py_file.relative_to(root).parts
            own = tiers.index(relative[0]) if len(relative) > 1 and relative[0] in tiers else len(tiers) + 1
            for node in ast.walk(ast.parse(py_file.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("case_timeline_builder."):
                    folder = node.module.split(".")[1]
                    if folder in tiers and folder != relative[0]:
                        self.assertLess(tiers.index(folder), own, f"{py_file.relative_to(root)} imports upward: {node.module}")

    def test_ai_filler_folders_only_import_the_ones_below_them(self) -> None:
        tiers = ["answers", "packs", "storage", "reports"]
        root = PACKAGES_ROOT / "case-timeline-ai-filler" / "src" / "case_timeline_ai_filler"
        for py_file in root.rglob("*.py"):
            relative = py_file.relative_to(root).parts
            own = tiers.index(relative[0]) if len(relative) > 1 and relative[0] in tiers else len(tiers) + 1  # cli.py sits above every folder
            for node in ast.walk(ast.parse(py_file.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("case_timeline_ai_filler."):
                    folder = node.module.split(".")[1]
                    if folder in tiers and folder != relative[0]:
                        self.assertLess(tiers.index(folder), own, f"{py_file.relative_to(root)} imports upward: {node.module}")

    def test_sei_collector_portal_never_imports_the_collection_that_uses_it(self) -> None:
        portal = PACKAGES_ROOT / "sei-collector" / "src" / "sei_collector" / "portal"
        for py_file in portal.rglob("*.py"):
            for node in ast.walk(ast.parse(py_file.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ImportFrom) and node.module:
                    self.assertFalse(node.module.startswith("sei_collector.collection"), f"{py_file.name} imports upward: {node.module}")

    def test_no_legacy_generic_or_old_packages_exist(self) -> None:
        existing = {p.name for p in PACKAGES_ROOT.iterdir() if p.is_dir()}
        self.assertEqual(existing, {"run-toolkit", "cade-text", "cade-case-store", "cade-dictionaries", "sei-collector", "case-timeline-builder", "case-timeline-ai-filler",
                                    "case-timeline-ai-runner", "case-consolidation"})

    def test_modules_stay_concise_and_modular(self) -> None:
        for py_file in PACKAGES_ROOT.glob("*/src/**/*.py"):
            line_count = len(py_file.read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(line_count, 260, f"{py_file} is too large ({line_count} lines)")
