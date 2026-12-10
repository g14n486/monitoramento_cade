import unittest

from case_timeline_builder.domain.dictionaries import Dictionaries, SearchTopic
from case_timeline_builder.audit.mentions import find_mentions
from case_timeline_builder.audit.mention_report import MentionFilter, mentions_of_case, summarize
from case_timeline_extraction_helpers import case_with

DECLARES = "Com fulcro na Lei, declarar o Ato de Concentração nº 08700.000726/2021-08 complexo, e determinar diligências."
CITES = "Em consonância com o Despacho 1056/2021, que declarou o caso complexo, defere-se o prazo."
LOOSE = "Fica mantido o RITO   ORDINÁRIO, conforme exposto."

TOPICS = (SearchTopic("complexidade", ("complexo", "complexidade")), SearchTopic("rito_ordinario", ("rito ordinário",)))
DICTIONARIES = Dictionaries(topics=TOPICS)


def report(titles, texts, selection=None):
    case, read_text = case_with(titles, texts)
    return mentions_of_case(case, DICTIONARIES, read_text, selection or MentionFilter())


class MentionTests(unittest.TestCase):
    def test_a_mention_says_where_it_is_and_keeps_the_words_around_it(self) -> None:
        (mention,) = report((("Despacho SG 1056", "2021-07-23"),), [[DECLARES]], MentionFilter(("complexidade",)))
        self.assertEqual((mention.sei_document_id, mention.document_kind, mention.date, mention.page, mention.pages), ("1000", "despacho_sg", "2021-07-23", 1, 1))
        self.assertTrue(mention.before.endswith("08700.000726/2021-08") and mention.after.startswith(", e determinar"))
        self.assertEqual(mention.matched.lower(), "complexo")

    def test_the_passage_a_strict_rule_reads_is_marked_and_a_mere_citation_is_not(self) -> None:
        found = report((("Despacho SG 1056", "2021-07-23"), ("Despacho SG 1582", "2021-10-26")), [[DECLARES], [CITES]], MentionFilter(("complexidade",)))
        self.assertEqual({m.sei_document_id: m.covered_by for m in found}, {"1000": "complexidade.declaracao", "1001": ""})

    def test_only_uncovered_mentions_are_kept_on_request(self) -> None:
        found = report((("Despacho SG 1056", "2021-07-23"), ("Despacho SG 1582", "2021-10-26")), [[DECLARES], [CITES]], MentionFilter(uncovered_only=True))
        self.assertEqual([m.sei_document_id for m in found], ["1001"])

    def test_terms_ignore_case_accents_and_extra_spaces(self) -> None:
        (mention,) = report((("Despacho SG 7", "2021-01-01"),), [[LOOSE]], MentionFilter(("rito_ordinario",)))
        self.assertEqual(mention.subject, "rito_ordinario")

    def test_a_topic_limited_to_some_kinds_ignores_the_others(self) -> None:
        topics = (SearchTopic("rito_ordinario", ("rito ordinário",), ("parecer",)),)
        case, read_text = case_with((("Despacho SG 7", "2021-01-01"),), [[LOOSE]])
        self.assertEqual(mentions_of_case(case, Dictionaries(topics=topics), read_text), ())

    def test_an_unknown_subject_is_refused_listing_the_known_ones(self) -> None:
        with self.assertRaisesRegex(ValueError, "complexidade"):
            report((("Despacho SG 7", "2021-01-01"),), [[LOOSE]], MentionFilter(("inexistente",)))

    def test_the_summary_counts_mentions_per_subject_and_kind(self) -> None:
        found = report((("Despacho SG 1056", "2021-07-23"), ("Despacho SG 1582", "2021-10-26")), [[DECLARES], [CITES]], MentionFilter(("complexidade",)))
        self.assertEqual(summarize(found), [{"assunto": "complexidade", "tipo_de_documento": "despacho_sg", "mencoes": 2, "cobertas_por_regra": 1, "sem_regra": 1, "documentos": 2}])

    def test_documents_without_text_give_no_mentions(self) -> None:
        self.assertEqual(report((("Despacho SG 7", "2021-01-01"),), []), ())

    def test_a_term_is_not_found_inside_a_longer_word(self) -> None:
        document_text = "A complexidade-zero não importa; descomplexo também não."
        found = find_mentions(case_documents(document_text), (SearchTopic("complexidade", ("complexo",)),))
        self.assertEqual(found, ())


def case_documents(text):
    from case_timeline_builder.extraction.case_documents import read_documents
    case, read_text = case_with((("Despacho SG 7", "2021-01-01"),), [[text]])
    return read_documents(case, frozenset({"despacho_sg"}), read_text)


if __name__ == "__main__":
    unittest.main()
