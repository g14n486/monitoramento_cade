import unittest

from case_timeline_builder.testing import AC_ORDINARIO_LABEL, AC_SUMARIO_LABEL
from case_timeline_extraction_helpers import analyze

# Real wording (cases 08700.004455/2016-94, 08700.006166/2023-59, 08700.000726/2021-08, 08700.001008/2019-26).
ADJOURNED = ("Após o voto do Conselheiro Relator i) pela condenação dos seguintes Representados, o julgamento do processo foi suspenso"
             " em razão de pedido de vista do Conselheiro.")
CONVICTED = "Decisão: O Plenário, por unanimidade, determinou a condenação de Comercial Armarinho Oliveira Ltda. ME, com aplicação de multa."
ACC = ("Decisão: O Plenário, unanimidade, conheceu da operação e por maioria aprovou-a condicionada à celebração e ao cumprimento de"
       " Acordo em Controle de Concentrações, nos termos do voto da Conselheira.")
SG_CLEARED = "Advogados: Fulano e outros. Decido pela aprovação, sem restrições. Publique-se."


def _events(analysis, event_type):
    return [(e.occurred_on, e.to_value, e.invalidated_by) for e in analysis.events if e.event_type == event_type]


class PlenaryOutcomeTests(unittest.TestCase):
    def test_a_session_with_a_request_to_review_is_not_a_judgment(self) -> None:
        analysis = analyze((("Certidão de Julgamento", "2021-06-22"), ("Certidão de Julgamento", "2021-08-20")), [[ADJOURNED], [CONVICTED]],
                           type_label="Finalístico: Processo Administrativo")
        self.assertEqual(_events(analysis, "julgado_pelo_tribunal"), [
            ("2021-06-22", "", "text_rule.resultado.plenario_sem_decisao"), ("2021-08-20", "", "")])
        self.assertEqual(_events(analysis, "decisao_tribunal"), [("2021-08-20", "condenacao", "")])
        self.assertEqual(_events(analysis, "sessao_sem_decisao"), [("2021-06-22", "pedido_de_vista_ou_adiamento", "")])

    def test_a_certificate_that_tells_the_earlier_request_to_review_and_then_decides_is_a_judgment(self) -> None:
        """The final certificate of 08700.004455/2016-94 retells the session suspended by the request to review, then gives the decision."""
        analysis = analyze((("Certidão de Julgamento", "2021-08-20"),), [[ADJOURNED + " Os demais acompanharam o voto vista. " + CONVICTED]],
                           type_label="Finalístico: Processo Administrativo")
        self.assertEqual((_events(analysis, "julgado_pelo_tribunal"), _events(analysis, "sessao_sem_decisao"), _events(analysis, "decisao_tribunal")),
                         ([("2021-08-20", "", "")], [], [("2021-08-20", "condenacao", "")]))

    def test_an_approval_with_a_merger_agreement_is_read_from_the_decision_field(self) -> None:
        analysis = analyze((("Certidão de Julgamento", "2022-02-09"),), [[ACC]], type_label=AC_ORDINARIO_LABEL)
        self.assertEqual(_events(analysis, "decisao_tribunal"), [("2022-02-09", "aprovado_com_acc", "")])

    def test_the_certificate_title_alone_gives_no_outcome(self) -> None:
        analysis = analyze((("Certidão de Julgamento", "2022-02-09"),), [["Certidão de Julgamento 192ª SESSÃO ORDINÁRIA"]], type_label=AC_ORDINARIO_LABEL)
        self.assertEqual((_events(analysis, "decisao_tribunal"), len(_events(analysis, "julgado_pelo_tribunal"))), ([], 1))


class SuperintendenceOutcomeTests(unittest.TestCase):
    def test_the_sg_clears_a_summary_merger_in_its_despacho(self) -> None:
        analysis = analyze((("Despacho SG 323", "2019-03-07"),), [[SG_CLEARED]], type_label=AC_SUMARIO_LABEL)
        self.assertEqual(_events(analysis, "decisao_superintendencia_geral"), [("2019-03-07", "aprovado_sem_restricoes", "")])

    def test_a_recommendation_in_a_technical_note_is_not_a_decision(self) -> None:
        analysis = analyze((("Nota Técnica 5", "2019-03-06"),), [["Ante o exposto, recomenda-se a aprovação sem restrições."]], type_label=AC_SUMARIO_LABEL)
        self.assertEqual(_events(analysis, "decisao_superintendencia_geral"), [])


if __name__ == "__main__":
    unittest.main()
