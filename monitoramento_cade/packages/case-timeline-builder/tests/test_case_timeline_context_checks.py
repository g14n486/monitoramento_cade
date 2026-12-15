import unittest
from dataclasses import replace

from case_timeline_builder.checks.context_checks import ALERT, SUPPORTS, check_context
from case_timeline_builder.domain.source_records import SourceKind
from case_timeline_builder.events.timeline_event import TimelineEvent
from case_timeline_builder.extraction.values.observations import Observation

OWN_NUMBER = "08700.005422/2019-12"
# Real excerpt (AC 2019): the certificate names the process it closes.
CERTIFICATE = ("CERTIFICO E DOU FÉ QUE, nesta data transcorreu em branco o prazo cabível para interposição de recurso ou avocação, "
               "transitando em julgado o Ato de Concentração nº 08700.005422/2019-12.")
# Real contexts: CNAE tables of a corporate group, read as text, attributed to the party named in the same paragraph.
OI_GROUP_TABLE = ("s de telecomunicações não Paggo Administradora de Ltda. especificadas anteriormente 64.91-3-00 - Sociedades de fomento "
                  "mercantil – factoring 64.99-9-99 - Outras atividades de serviç")
SEARA_GROUP_TABLE = (".A. 10.12-1-01 - Abate de aves Seara Alimentos Norte Ltda. (nova 10.12-1-01 - Abate de aves; denominação da Anhambi "
                     "Alimentos Norte 01.55-5-05 - Produção de ovos; Ltda.)")

EVENT = TimelineEvent("transito_em_julgado", "2019-12-20", "documento", "", "", "", SourceKind.DOCUMENT_TEXT, "protocol:77", "777", "Certidão", 1, CERTIFICATE,
                      "text_rule.transito_em_julgado.certidao", "observado", "direto")
CNAE = Observation("cnae", "6491-3/00", "protocol:30", "300", 31, "Oi S.A", "mesmo_paragrafo", ("Oi S.A",), "documento", "64.91-3-00", OI_GROUP_TABLE,
                   "cnae.codigo", "observado")


def checks_of(events=(), observations=()):
    return [(c.item_kind, c.check_id, c.result) for c in check_context(OWN_NUMBER, tuple(events), tuple(observations))]


class EventContextTests(unittest.TestCase):
    def test_an_excerpt_that_names_this_process_supports_the_event(self) -> None:
        self.assertEqual(checks_of([EVENT]), [("evento", "contexto.processo_no_trecho", SUPPORTS)])

    def test_an_excerpt_that_names_only_another_process_is_an_alert(self) -> None:
        other = replace(EVENT, excerpt=CERTIFICATE.replace(OWN_NUMBER, "08700.000001/2015-01"))
        (check,) = check_context(OWN_NUMBER, (other,), ())
        self.assertEqual((check.result, check.detail), (ALERT, "o trecho cita 08700.000001/2015-01 e não este processo"))

    def test_an_excerpt_without_a_process_number_says_nothing(self) -> None:
        self.assertEqual(checks_of([replace(EVENT, excerpt="transitando em julgado o presente Ato de Concentração.")]), [])

    def test_an_event_of_a_cancelled_document_is_not_checked(self) -> None:
        self.assertEqual(checks_of([replace(EVENT, invalidated_by="movement:9", invalidated_at="2020-01-01")]), [])

    def test_only_events_read_from_a_text_are_checked_by_their_excerpt(self) -> None:
        self.assertEqual(checks_of([replace(EVENT, source_kind=SourceKind.DOCUMENT_TITLE)]), [])

    def test_the_check_names_the_item_by_its_stable_key(self) -> None:
        (check,) = check_context(OWN_NUMBER, (EVENT,), ())
        self.assertEqual((check.item_key, check.document_ref, check.page), (EVENT.item_key, "protocol:77", 1))
        self.assertEqual(EVENT.item_key, "evento:text_rule.transito_em_julgado.certidao:protocol:77:1:")


class CnaeOwnerContextTests(unittest.TestCase):
    def test_a_cnae_whose_passage_names_another_company_of_the_group_is_an_alert(self) -> None:
        (check,) = check_context(OWN_NUMBER, (), (CNAE,))
        self.assertEqual((check.item_kind, check.check_id, check.result), ("observacao", "contexto.outra_empresa_no_trecho", ALERT))
        self.assertIn("Paggo Administradora de Ltda.", check.detail)

    def test_a_subsidiary_with_a_longer_name_is_another_company(self) -> None:
        seara = replace(CNAE, subject="Seara Alimentos Ltda", context=SEARA_GROUP_TABLE)
        self.assertEqual([c.detail for c in check_context(OWN_NUMBER, (), (seara,))], ["o trecho também nomeia: Seara Alimentos Norte Ltda."])

    def test_a_passage_that_names_only_the_owner_says_nothing(self) -> None:
        self.assertEqual(checks_of(observations=[replace(CNAE, context="Oi S.A. 61.10-8-01 - Serviços de telefonia fixa comutada")]), [])

    def test_only_a_cnae_is_checked_for_its_owner_not_a_cnpj_or_a_cited_document(self) -> None:
        """A CNPJ is printed beside its own company: the passage naming others is the rule, not a sign of a wrong owner."""
        self.assertEqual(checks_of(observations=[replace(CNAE, kind="cnpj", value="02.421.421/0001-11")]), [])

    def test_a_cnae_without_an_owner_is_not_checked(self) -> None:
        self.assertEqual(checks_of(observations=[replace(CNAE, subject="", subject_basis="nenhuma")]), [])


if __name__ == "__main__":
    unittest.main()
