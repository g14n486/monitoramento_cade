import unittest

from case_timeline_builder.domain.dictionaries import Dictionaries
from case_timeline_builder.analysis.case_analysis import analyze_case
from case_timeline_builder.analysis.case_summary import summarize_case
from case_timeline_extraction_helpers import case_with
from case_timeline_fixtures import AC_ORDINARIO_LABEL

AS_OF = "2026-12-31"
PP = "Finalístico: Procedimento Preparatório de Inquérito Administrativo para Apuração de Infrações à Ordem Econômica"
COMPLEXITY = "Com fulcro na Lei, declarar o Ato de Concentração nº 08700.000001/2026-00 complexo, e determinar diligências."
ORDINARY_PARECER = "Ementa: Ato de Concentração. Rito Ordinário. Lei nº 12.529/2011. Requerentes: Futebol Forte União"


EDITAL = ("Nos termos do art. 53, § 2º, da Lei nº 12.529/2011, dá-se publicidade ao Ato de Concentração nº 08700.000001/2026-00. "
          "Natureza da operação: aquisição de controle. Setor econômico envolvido: comércio atacadista de carnes bovinas e suínas e processados (CNAE 4634-6/01).")
FORM = "Atividade / Código CNAE 10.12-1-01 - Abate de aves 10.12-1-01 - Abate de aves Seara Alimentos Ltda. 10.13-9-01 - Fabricação"


def summary_of(titles, texts=None, as_of=AS_OF, **options):
    case, read_text = case_with(titles, texts, **options)
    return summarize_case(case, analyze_case(case, Dictionaries(), read_text), as_of)


class CaseSummaryTests(unittest.TestCase):
    def test_class_and_rite_come_with_the_evidence_they_rest_on(self) -> None:
        summary = summary_of((("Parecer 11", "2021-11-02"),), [[ORDINARY_PARECER]])
        self.assertEqual((summary.rite, summary.rite_basis), ("ordinario", "rito_adotado"))

    def test_a_declared_complexity_is_one_and_an_undeclared_one_is_unknown_not_zero(self) -> None:
        declared = summary_of((("Despacho SG 1056", "2021-07-23"),), [[COMPLEXITY]])
        silent = summary_of((("Despacho SG 7", "2021-07-23"),), [["Nada a declarar aqui."]])
        self.assertEqual((declared.complexo, declared.complexity_declared_on), (1, "2021-07-23"))
        self.assertEqual((silent.complexo, silent.complexity_declared_on), (None, None))

    def test_the_class_chain_is_counted_and_the_current_class_is_the_last_instauration(self) -> None:
        summary = summary_of((("Despacho SG Instauração PP 1", "2022-01-10"), ("Despacho SG Instauração IA 2", "2023-01-10")), type_label=PP)
        self.assertEqual((summary.case_class, summary.class_change_count), ("IA", 1))

    def test_an_archived_case_has_a_closing_date_and_the_days_it_took(self) -> None:
        summary = summary_of((("Despacho SG Instauração PP 1", "2022-01-10"), ("Despacho SG Arquivamento PP 8", "2022-03-24")), type_label=PP,
                             registration_date="2022-01-03")
        self.assertEqual((summary.phase, summary.closed_on, summary.closing_basis, summary.days_to_closing), ("encerrada", "2022-03-24", "arquivamento", 80))

    def test_a_plain_certidao_that_certifies_the_final_judgment_closes_an_ac(self) -> None:
        # Real text (AC 08700.005422/2019-12): the certificate is titled only "Certidão", so the title rule cannot see it.
        text = ("CERTIFICO E DOU FÉ QUE , nesta data transcorreu em branco o prazo cabível para interposição de recurso ou avocação, "
                "transitando em julgado o Ato de Concentração nº 08700.005422/2019-12.")
        summary = summary_of((("Certidão", "2019-12-20"),), [[text]], registration_date="2019-11-07")
        self.assertEqual((summary.closed_on, summary.closing_basis), ("2019-12-20", "transito_em_julgado"))

    def test_a_certidao_about_something_else_does_not_close_the_case(self) -> None:
        text = "Certifico, em atenção ao Pedido de Renúncia nº SEI 0705508, que o cadastro do advogado foi desativado do SEI do Cade."
        summary = summary_of((("Certidão", "2020-01-10"),), [[text]])
        self.assertEqual((summary.closed_on, summary.closing_basis), (None, None))

    def test_a_citation_of_an_old_final_judgment_in_another_kind_of_document_does_not_close_the_case(self) -> None:
        text = "Como no AC 08700.000001/2015-00, já transitado em julgado, a SG entende que o rito sumário é cabível."
        summary = summary_of((("Parecer 3", "2026-01-10"),), [[text]])
        self.assertEqual(summary.closed_on, None)

    def test_the_end_of_the_sg_phase_closes_the_phase_but_not_the_case(self) -> None:
        # Real shape (PA 08700.009531/2022-04): "Despacho SG Encerramento PA - Condenação" sends the case to the Tribunal.
        summary = summary_of((("Despacho SG Instauração PA 1", "2022-12-06"), ("Despacho SG Encerramento PA - Condenação 12", "2025-06-30")), type_label=PP)
        self.assertEqual((summary.phase, summary.closed_on, summary.closing_basis, summary.days_to_closing), ("encerrada", None, None, None))

    def test_a_final_judgment_after_the_sg_phase_ended_closes_the_case(self) -> None:
        text = "CERTIFICO que transitou em julgado o Processo Administrativo nº 08700.009531/2022-04."
        summary = summary_of((("Despacho SG Encerramento PA - Condenação 12", "2025-06-30"), ("Certidão de Trânsito em Julgado", "2025-12-01")),
                             [[], [text]], type_label=PP, registration_date="2022-12-05")
        self.assertEqual((summary.closed_on, summary.closing_basis), ("2025-12-01", "transito_em_julgado"))

    def test_an_open_case_has_no_closing_and_no_duration(self) -> None:
        summary = summary_of((("Despacho SG Instauração PP 1", "2022-01-10"),), type_label=PP)
        self.assertEqual((summary.phase, summary.closed_on, summary.days_to_closing), ("aberta", None, None))

    def test_meetings_and_dee_are_counted_from_documents_and_units(self) -> None:
        summary = summary_of((("Lista de Presença", "2026-05-02"), ("Lista de Presença", "2026-06-02")), movements=(("Documento enviado", "2026-05-03T10:00:00", "DEE"),))
        self.assertEqual((summary.meeting_document_count, summary.dee_involved), (2, 1))

    def test_dee_involvement_is_zero_when_no_document_or_movement_comes_from_that_unit(self) -> None:
        self.assertEqual(summary_of((("Despacho SG 7", "2026-05-02"),)).dee_involved, 0)

    def test_counts_and_the_latest_movement_are_stored_for_the_dossier_header(self) -> None:
        summary = summary_of((("Despacho SG 7", "2026-05-02"),), movements=(("Conclusão", "2026-05-03T10:00:00", "SG"), ("Reabertura", "2026-06-01T09:00:00", "DIAP")))
        self.assertEqual((summary.protocol_count, summary.movement_count, summary.last_movement_unit, summary.last_movement_at[:10]), (1, 2, "DIAP", "2026-06-01"))

    def test_the_sector_is_the_one_the_edital_declares_not_the_most_repeated_cnae_of_a_group(self) -> None:
        summary = summary_of((("Edital 402", "2026-05-02"), ("Formulário de Notificação de AC", "2026-05-03")), [[EDITAL], [FORM]])
        self.assertEqual((summary.declared_sector_cnae, summary.operation_nature), ("4634-6/01", "aquisição de controle"))

    def test_without_an_edital_the_sector_stays_unknown(self) -> None:
        summary = summary_of((("Formulário de Notificação de AC", "2026-05-03"),), [[FORM]])
        self.assertEqual((summary.declared_sector_cnae, summary.operation_nature), (None, None))

    def test_a_case_with_no_evidence_of_rite_leaves_it_empty(self) -> None:
        summary = summary_of((("Despacho SG 7", "2026-05-02"),), type_label="Finalístico: Consulta")
        self.assertIsNone(summary.rite)

    def test_an_ac_has_no_instauracao_so_its_class_comes_from_the_kind_of_case(self) -> None:
        summary = summary_of((), type_label=AC_ORDINARIO_LABEL)
        self.assertEqual((summary.case_class, summary.case_class_basis), ("AC", "perfil_do_tipo_cadastral"))

    def test_the_class_label_of_an_ac_is_the_cadastral_one_dated_at_collection(self) -> None:
        summary = summary_of((), type_label=AC_ORDINARIO_LABEL)
        self.assertEqual((summary.rite, summary.rite_basis), ("ordinario", "tipo_cadastral_na_coleta"))


if __name__ == "__main__":
    unittest.main()
