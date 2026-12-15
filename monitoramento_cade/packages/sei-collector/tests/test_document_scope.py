import unittest

from sei_collector.collection.document_scope import DocumentScope


class DocumentScopeTests(unittest.TestCase):
    def test_skips_a_listed_type_and_its_numbered_titles_only(self) -> None:
        scope = DocumentScope(skipped_types=("E-mail", "Ofício"))
        self.assertFalse(scope.includes("E-mail"))
        self.assertFalse(scope.includes("Ofício 2573"))
        self.assertTrue(scope.includes("E-mail Cade (Deferimento Dilação Prazo -"))
        self.assertTrue(scope.includes("Ofício Circular"))
        self.assertTrue(scope.includes("Nota Técnica 12"))

    def test_everything_includes_every_type(self) -> None:
        self.assertTrue(DocumentScope.everything().includes("E-mail"))


if __name__ == "__main__":
    unittest.main()
