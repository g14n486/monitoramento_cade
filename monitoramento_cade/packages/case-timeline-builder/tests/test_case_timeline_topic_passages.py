import tempfile
import unittest
from pathlib import Path

from case_timeline_builder.analysis.case_analysis import analyze_case
from case_timeline_builder.domain.dictionaries import Dictionaries, SearchTopic, load_dictionaries
from case_timeline_extraction_helpers import case_with

REAL_DICT = Path(__file__).resolve().parents[3] / "dict"
MARKET = SearchTopic("mercado_relevante", ("mercado relevante", "dimensão geográfica"))
TEXT_1 = "A delimitação do Mercado Relevante considera a dimensão geográfica nacional."
TEXT_2 = "Nada a declarar."


def passages_of(titles, texts, topics=(MARKET,)):
    case, read_text = case_with(titles, texts)
    return analyze_case(case, Dictionaries(analysis_topics=tuple(topics)), read_text).topic_passages


class TopicPassageTests(unittest.TestCase):
    def test_a_page_that_discusses_the_topic_is_recorded_with_how_many_times_it_does(self) -> None:
        (passage,) = passages_of((("Parecer 11", "2021-11-02"),), [[TEXT_1]])
        self.assertEqual((passage.subject, passage.page, passage.hits, passage.document_ref), ("mercado_relevante", 1, 2, "protocol:1000"))

    def test_pages_that_do_not_mention_the_topic_leave_no_row(self) -> None:
        self.assertEqual(passages_of((("Parecer 11", "2021-11-02"),), [[TEXT_2]]), ())

    def test_the_match_ignores_case_and_accents(self) -> None:
        (passage,) = passages_of((("Parecer 11", "2021-11-02"),), [["MERCADO RELEVANTE e DIMENSAO GEOGRAFICA"]])
        self.assertEqual(passage.hits, 2)

    def test_a_topic_limited_to_some_kinds_ignores_the_others(self) -> None:
        limited = SearchTopic("mercado_relevante", ("mercado relevante",), ("voto",))
        self.assertEqual(passages_of((("Parecer 11", "2021-11-02"),), [[TEXT_1]], (limited,)), ())

    def test_the_official_dictionary_tracks_the_relevant_market_as_an_analytic_topic(self) -> None:
        subjects = {t.subject for t in load_dictionaries(REAL_DICT).analysis_topics}
        self.assertIn("mercado_relevante", subjects)

    def test_analytic_topics_do_not_leak_into_the_topics_that_drive_the_ai_packs(self) -> None:
        self.assertNotIn("mercado_relevante", {t.subject for t in load_dictionaries(REAL_DICT).topics})

    def test_a_missing_file_means_no_analytic_topic(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(load_dictionaries(Path(directory)).analysis_topics, ())


if __name__ == "__main__":
    unittest.main()
