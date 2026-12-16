import ast
import unittest
from pathlib import Path

PACKAGES_ROOT = Path(__file__).resolve().parent.parent / "packages"


class TestPackageBoundaries(unittest.TestCase):
    def test_packages_respect_unidirectional_dependencies(self) -> None:
        stages = {"sei_collector", "timeline_builder", "ai_reading", "consolidation"}
        network = {"requests", "httpx", "urllib", "http", "socket"}
        forbidden_by_package = {
            # The four libraries sit below every stage; run-toolkit and document-text depend on no other project package.
            "run-toolkit": stages | {"case_store", "document_text", "dictionaries"},
            "document-text": stages | {"case_store", "run_toolkit", "dictionaries"},
            "case-store": stages | {"document_text", "dictionaries"},
            "dictionaries": stages | network,
            "sei-collector": stages - {"sei_collector"},
            # The timeline builder only reads the database: no collector, no network.
            "timeline-builder": {"sei_collector", "ai_reading"} | network,
            # The AI stage talks to a model only through the Claude Code CLI (runner/, below): no collector, no network, no model client.
            "ai-reading": {"sei_collector", "consolidation"} | network | {"anthropic", "openai"},
            # The consolidation reads the builder's and the AI stage's tables by SQL, never their code: the tables are the contract between stages.
            "consolidation": (stages - {"consolidation"}) | {"document_text"} | network,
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

    def test_the_runner_touches_files_only_and_the_rest_of_the_stage_reaches_it_only_through_the_command_line(self) -> None:
        """runner/ calls the model through the ``claude`` process and exchanges files with the rest of the stage: no database, no other package
        of the project but run-toolkit (config.toml: paths, [ai_runner], [leitura]). Only cli.py dispatches to it, before opening the base."""
        source = PACKAGES_ROOT / "ai-reading" / "src" / "ai_reading"
        allowed_in_runner = {"ai_reading.runner", "run_toolkit"}
        project = {"case_store", "document_text", "dictionaries", "timeline_builder", "sei_collector", "consolidation", "ai_reading", "run_toolkit"}
        for py_file in source.rglob("*.py"):
            in_runner = py_file.relative_to(source).parts[0] == "runner"
            for node in ast.walk(ast.parse(py_file.read_text(encoding="utf-8"))):
                names = [node.module] if isinstance(node, ast.ImportFrom) and node.module else [a.name for a in node.names] if isinstance(node, ast.Import) else []
                for name in names:
                    if in_runner:
                        self.assertNotEqual(name.split(".")[0], "sqlite3", f"{py_file.name} must not open a database")
                        if name.split(".")[0] in project:
                            self.assertTrue(any(name == a or name.startswith(a + ".") for a in allowed_in_runner), f"{py_file.name} imports {name}")
                    elif name.startswith("ai_reading.runner"):
                        self.assertEqual(py_file.name, "cli.py", f"{py_file.relative_to(source)} reaches the runner without the command line")

    def test_the_ai_stage_uses_the_builder_only_through_its_vocabulary_and_its_tables(self) -> None:
        """ai-reading reads the builder's rows and records a value a person confirmed, as the builder's ``record`` does; text and
        dictionaries come from the libraries. Anything else of the builder (rules, extraction, analysis) stays out of ai-reading."""
        allowed = {"timeline_builder.storage.timeline_tables", "timeline_builder.storage.entry_storage",
                   "timeline_builder.storage.extraction_storage", "timeline_builder.events.state_as_of",
                   "timeline_builder.extraction.third_parties.mention_roles"}
        for py_file in (PACKAGES_ROOT / "ai-reading" / "src").rglob("*.py"):
            for node in ast.walk(ast.parse(py_file.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("timeline_builder"):
                    used = node.module
                    self.assertTrue(used.startswith("timeline_builder.domain.") or used in allowed, f"{py_file.name} imports {used}")

    def test_timeline_builder_folders_only_import_the_ones_below_them(self) -> None:
        tiers = ["domain", "triggers", "entries", "extraction", "events", "analysis", "storage", "audit"]
        root = PACKAGES_ROOT / "timeline-builder" / "src" / "timeline_builder"
        for py_file in root.rglob("*.py"):
            relative = py_file.relative_to(root).parts
            own = tiers.index(relative[0]) if len(relative) > 1 and relative[0] in tiers else len(tiers) + 1
            for node in ast.walk(ast.parse(py_file.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("timeline_builder."):
                    folder = node.module.split(".")[1]
                    if folder in tiers and folder != relative[0]:
                        self.assertLess(tiers.index(folder), own, f"{py_file.relative_to(root)} imports upward: {node.module}")

    def test_ai_reading_folders_only_import_the_ones_below_them(self) -> None:
        tiers = ["answers", "packs", "storage", "reports"]
        root = PACKAGES_ROOT / "ai-reading" / "src" / "ai_reading"
        for py_file in root.rglob("*.py"):
            relative = py_file.relative_to(root).parts
            own = tiers.index(relative[0]) if len(relative) > 1 and relative[0] in tiers else len(tiers) + 1  # cli.py sits above every folder
            for node in ast.walk(ast.parse(py_file.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("ai_reading."):
                    folder = node.module.split(".")[1]
                    if folder in tiers and folder != relative[0]:
                        self.assertLess(tiers.index(folder), own, f"{py_file.relative_to(root)} imports upward: {node.module}")

    def test_every_folder_is_in_a_tier_or_named_as_sitting_above_them(self) -> None:
        """A folder renamed or added falls out of the tier lists above and would stop being checked without notice."""
        layout = {"timeline-builder": ({"domain", "triggers", "entries", "extraction", "events", "analysis", "storage", "audit"},
                                       {"checks", "dictionary_suggestions", "pattern_validation"}),
                  "ai-reading": ({"answers", "packs", "storage", "reports"}, {"cloze", "reading", "runner"})}
        for package, (tiered, above) in layout.items():
            root = PACKAGES_ROOT / package / "src" / package.replace("-", "_")
            folders = {p.name for p in root.iterdir() if p.is_dir() and p.name != "__pycache__"}
            self.assertEqual(folders, tiered | above, package)

    def test_sei_collector_portal_never_imports_the_collection_that_uses_it(self) -> None:
        portal = PACKAGES_ROOT / "sei-collector" / "src" / "sei_collector" / "portal"
        for py_file in portal.rglob("*.py"):
            for node in ast.walk(ast.parse(py_file.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ImportFrom) and node.module:
                    self.assertFalse(node.module.startswith("sei_collector.collection"), f"{py_file.name} imports upward: {node.module}")

    def test_no_legacy_generic_or_old_packages_exist(self) -> None:
        existing = {p.name for p in PACKAGES_ROOT.iterdir() if p.is_dir()}
        self.assertEqual(existing, {"run-toolkit", "document-text", "case-store", "dictionaries", "sei-collector", "timeline-builder", "ai-reading",
                                    "consolidation"})

    def test_modules_stay_concise_and_modular(self) -> None:
        for py_file in PACKAGES_ROOT.glob("*/src/**/*.py"):
            line_count = len(py_file.read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(line_count, 260, f"{py_file} is too large ({line_count} lines)")
