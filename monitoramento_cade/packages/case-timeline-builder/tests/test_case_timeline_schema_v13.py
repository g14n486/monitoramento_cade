import unittest

from case_timeline_builder.extraction.parties.parties import party_key


class PartyKeyTests(unittest.TestCase):
    def test_spellings_of_the_same_company_share_a_key(self) -> None:
        # Real spellings from AC 08700.000726/2021-08 and its documents.
        for spellings in (("TIM S A", "TIM S.A.", "Tim S.A"), ("Oi S.A", "OI S/A", "Oi"), ("Telefônica Brasil SA", "TELEFONICA BRASIL S.A.")):
            with self.subTest(spellings=spellings):
                self.assertEqual(len({party_key(name) for name in spellings}), 1)

    def test_a_different_legal_entity_keeps_a_different_key(self) -> None:
        # A football SAF is not the association it came from; Ltda and S.A. are dropped, SAF is not.
        self.assertNotEqual(party_key("S.A.F. Botafogo"), party_key("Botafogo"))
        self.assertNotEqual(party_key("Claro S.A."), party_key("Claro Participações S.A."))

    def test_the_key_is_readable(self) -> None:
        self.assertEqual(party_key("Ifood.com Agência de Restaurantes Online S. A."), "ifood com agencia de restaurantes online")


if __name__ == "__main__":
    unittest.main()
