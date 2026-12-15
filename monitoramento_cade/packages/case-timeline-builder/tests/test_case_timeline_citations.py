import unittest

from case_timeline_builder.extraction.values.citations import case_citations
from case_timeline_builder.extraction.values.observations import Observation

OWN = "08700.000001/2026-00"


def cited(value: str, source_ref="protocol:1", page=1, kind="processo_citado") -> Observation:
    return Observation(kind, value, source_ref, "100", page, "", "nenhuma", (), "caso", value, "", "processo_citado", "observado")


class CaseCitationTests(unittest.TestCase):
    def test_a_process_cited_in_a_document_is_a_citation_with_its_page_and_how_often(self) -> None:
        (citation,) = case_citations(OWN, (), [cited("08700.000002/2025-02", page=3), cited("08700.000002/2025-02", page=3), cited("08700.000002/2025-02", page=2)])
        self.assertEqual((citation.cited_process, citation.document_ref, citation.first_page, citation.mentions), ("08700.000002/2025-02", "protocol:1", 2, 3))

    def test_a_case_citing_itself_is_not_a_citation(self) -> None:
        self.assertEqual(case_citations(OWN, (), [cited(OWN)]), ())

    def test_a_cited_process_the_portal_lists_as_related_is_marked_so(self) -> None:
        citations = case_citations(OWN, ("08700000002202502",), [cited("08700.000002/2025-02"), cited("08700.000003/2025-03")])
        self.assertEqual({c.cited_process: c.kind for c in citations}, {"08700.000002/2025-02": "relacionado", "08700.000003/2025-03": "citado"})

    def test_the_same_process_in_two_documents_is_two_citations(self) -> None:
        citations = case_citations(OWN, (), [cited("08700.000002/2025-02", "protocol:1"), cited("08700.000002/2025-02", "protocol:2")])
        self.assertEqual(sorted(c.document_ref for c in citations), ["protocol:1", "protocol:2"])

    def test_other_kinds_of_observation_are_ignored(self) -> None:
        self.assertEqual(case_citations(OWN, (), [cited("4711-3/02", kind="cnae")]), ())


if __name__ == "__main__":
    unittest.main()
