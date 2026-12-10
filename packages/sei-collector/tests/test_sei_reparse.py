import unittest

from support import CASE_NORMALIZED, WorkspaceTestCase

GARBLED_TITLE = "Questionário RÃ\u0081DIO E TELEVISÃƒO RECORD S.A."


class ReparseTests(WorkspaceTestCase):
    def _cached_page(self):
        return self.cli.root / "var" / "cache" / "sei" / "cases" / CASE_NORMALIZED / "case_page.html"

    def test_reparse_rewrites_titles_from_the_cache_without_touching_the_network(self) -> None:
        self.cli.invoke("discover", "--type", "summary_merger")
        with self.database() as db:
            original = db.execute("SELECT document_type FROM case_protocols WHERE position = (SELECT MIN(position) FROM case_protocols)").fetchone()[0]
            db.execute("UPDATE case_protocols SET document_type = ? WHERE position = (SELECT MIN(position) FROM case_protocols)", (GARBLED_TITLE,))
            db.commit()
        requests_before = len(self.portal.requests)

        code, summary = self.cli.invoke("reparse")

        self.assertEqual((code, summary["cases_reparsed"], summary["cases_without_cache"]), (0, 1, 0))
        self.assertEqual(len(self.portal.requests), requests_before)
        with self.database() as db:
            self.assertEqual(db.execute("SELECT document_type FROM case_protocols WHERE position = (SELECT MIN(position) FROM case_protocols)").fetchone()[0], original)

    def test_reparse_reports_cases_whose_cached_page_is_gone(self) -> None:
        self.cli.invoke("discover", "--type", "summary_merger")
        self._cached_page().unlink()

        code, summary = self.cli.invoke("reparse")

        self.assertEqual((code, summary["cases_reparsed"], summary["cases_without_cache"]), (0, 0, 1))


if __name__ == "__main__":
    unittest.main()
