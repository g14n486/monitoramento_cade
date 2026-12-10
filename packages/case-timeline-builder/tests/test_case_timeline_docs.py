import unittest
from pathlib import Path

from case_timeline_builder.docs_generator import DOCS_DIR_DEFAULT, check_docs, generated_documents
from case_timeline_builder.domain.premises import PREMISES, Coverage
from case_timeline_builder.triggers import ALL_TRIGGERS
from case_timeline_builder.domain.variables import VARIABLES

DOCS = Path(__file__).resolve().parents[3] / DOCS_DIR_DEFAULT
HAND_WRITTEN = ("README.md", "decisions.md", "fixtures.md")


class CaseTimelineDocsTests(unittest.TestCase):
    def test_generated_documents_are_up_to_date_with_the_registries(self) -> None:
        self.assertEqual(check_docs(DOCS), [], "run: uv run case-timeline-builder docs")

    def test_every_trigger_variable_and_premise_is_documented(self) -> None:
        documents = generated_documents()
        for trigger in ALL_TRIGGERS:
            self.assertIn(f"### {trigger.trigger_id}", documents["triggers.md"])
        for variable in VARIABLES:
            self.assertIn(f"`{variable.key}`", documents["variables.md"])
        for premise in PREMISES:
            self.assertIn(f"**{premise.premise_id}**", documents["premises.md"])

    def test_pending_premises_are_listed_as_known_gaps(self) -> None:
        for premise in PREMISES:
            if premise.coverage is Coverage.PENDING:
                self.assertIn(f"- **{premise.premise_id}** ainda não é honrada", generated_documents()["premises.md"])

    def test_hand_written_documents_exist_and_record_decisions_d01_to_d08(self) -> None:
        for name in HAND_WRITTEN:
            self.assertTrue((DOCS / name).is_file(), name)
        decisions = (DOCS / "decisions.md").read_text(encoding="utf-8")
        for number in range(1, 9):
            self.assertIn(f"D-0{number}", decisions)

    def test_the_readme_links_every_document_of_the_folder(self) -> None:
        readme = (DOCS / "README.md").read_text(encoding="utf-8")
        for name in (*HAND_WRITTEN[1:], "triggers.md", "premises.md", "variables.md", "extraction.md"):
            self.assertIn(name, readme)


if __name__ == "__main__":
    unittest.main()
