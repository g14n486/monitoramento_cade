"""What a dashboard reads: the movements, the dated events and the stages of each case, and the ``painel_*`` views over them.

The seed is the one of test_consolidation (process 1: an open ordinary AC with a petition, an SG opinion and a letter; process 2: a
closed procedure), plus the movements the portal lists for them.
"""

import unittest

from test_consolidation import _EVENT, OTHER_PROCESS, PROCESS, ConsolidationTestCase

CASE, OTHER_CASE = "08700000001202601", "08700000002202602"
_MOVEMENT = ("INSERT INTO case_movements (case_id, movement_order, sei_movement_id, occurred_at, unit, unit_name, description, event_category,"
             " referenced_document_id, first_seen_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, '')")
MOVEMENTS = ((_MOVEMENT, (1, 0, "m1", "2026-01-10T09:00:00", "PROT", "Protocolo", "Processo autuado", "other", "")),
             (_MOVEMENT, (1, 1, "m2", "2026-01-10T10:00:00", "CGAA4", "Coordenação 4", "Registro de documento externo público 10 (Petição)",
                          "document_registered", "10")),
             (_MOVEMENT, (1, 2, "m3", "2026-03-02T16:30:00", "SG", "Superintendência", "Processo recebido na unidade", "unit_transfer", "")),
             (_MOVEMENT, (1, 3, "m4", "2026-03-03T08:00:00", "SG", "Superintendência", "Documento 999 cancelado", "document_cancelled", "999")),
             (_MOVEMENT, (2, 0, "m5", "2026-03-01T09:00:00", "PROT", "Protocolo", "Processo autuado", "other", "")))


class MovementTests(ConsolidationTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.rebuild_after(*MOVEMENTS)

    def test_every_movement_of_a_process_is_kept_in_the_portals_order_with_its_unit_and_category(self) -> None:
        self.assertEqual(self.rows("SELECT ordem, ocorrido_em, unidade, categoria FROM processo_andamento WHERE id_sei_process = ? ORDER BY ordem", PROCESS),
                         [(0, "2026-01-10T09:00:00", "PROT", "other"), (1, "2026-01-10T10:00:00", "CGAA4", "document_registered"),
                          (2, "2026-03-02T16:30:00", "SG", "unit_transfer"), (3, "2026-03-03T08:00:00", "SG", "document_cancelled")])

    def test_the_document_a_movement_cites_is_resolved_and_one_not_in_the_base_keeps_only_its_number(self) -> None:
        self.assertEqual(self.rows("SELECT protocolo_citado, id_sei_document FROM processo_andamento WHERE id_sei_process = ? AND protocolo_citado <> ''"
                                   " ORDER BY ordem", PROCESS), [("10", "10"), ("999", "")])

    def test_the_case_says_its_last_movement_whether_or_not_anything_proves_it_open(self) -> None:
        self.assertEqual(self.rows("SELECT ultimo_andamento_em, ultimo_andamento_unidade FROM caso WHERE id_case = ?", CASE), [("2026-03-03T08:00:00", "SG")])

    def test_the_dashboard_timeline_leaves_out_transfers_between_units(self) -> None:
        self.assertEqual(self.rows("SELECT ordem FROM painel_andamento WHERE processo = ? ORDER BY ordem", PROCESS), [(0,), (1,), (3,)])


class EventTests(ConsolidationTestCase):
    def test_each_event_names_the_document_page_and_excerpt_that_prove_it(self) -> None:
        self.assertEqual(self.rows("SELECT tipo, data, id_sei_document, pagina, trecho, forca_da_prova FROM caso_evento WHERE id_case = ? AND tipo = 'rito_adotado'", CASE),
                         [("rito_adotado", "2026-02-01", "11", 1, "EMENTA: Procedimento Ordinário", "direto")])

    def test_the_registration_of_the_principal_process_is_an_event_read_from_the_portals_header(self) -> None:
        self.assertEqual(self.rows("SELECT data, fonte, id_sei_process FROM caso_evento WHERE tipo = 'autuacao' ORDER BY id_case"),
                         [("2026-01-10", "cabecalho_do_caso", PROCESS), ("2026-03-01", "cabecalho_do_caso", OTHER_PROCESS)])

    def test_the_dashboard_leaves_out_invalidated_events_and_the_type_read_on_the_day_of_collection(self) -> None:
        self.rebuild_after(("UPDATE case_timeline_events SET invalidated_by = 'regra x' WHERE event_type = 'complexidade_declarada'",),
                           ("INSERT INTO case_timeline_events (case_id, event_type, occurred_on, date_basis, attribute, from_value, to_value, source_kind, document_ref, page,"
                            " excerpt, trigger_id, trigger_status, evidence_strength, invalidated_by, invalidated_at) VALUES (1, 'tipo_cadastral_na_coleta',"
                            " '2026-12-10', 'coleta', 'classe', '', 'AC', 'tipo_cadastral', NULL, 0, '', 't', 'observado', 'direto', '', '')",))
        self.assertEqual(self.rows("SELECT tipo FROM painel_evento WHERE processo = ? ORDER BY data, tipo", PROCESS), [("autuacao",), ("rito_adotado",)])


class SituationTests(ConsolidationTestCase):
    def test_a_case_whose_instruction_the_sg_closed_is_still_running_at_the_tribunal(self) -> None:
        self.rebuild_after(("UPDATE case_timeline_case_summary SET phase = 'encerrada' WHERE case_id = 1",),
                           ("INSERT INTO case_timeline_events (case_id, event_type, occurred_on, date_basis, attribute, from_value, to_value, source_kind, document_ref, page,"
                            " excerpt, trigger_id, trigger_status, evidence_strength, invalidated_by, invalidated_at) VALUES (1, 'encerramento', '2026-06-30',"
                            " 'documento', 'resultado', '', 'Condenação', 'titulo_do_documento', 'protocol:11', 0, '', 't', 'observado', 'direto', '', '')",))
        self.assertEqual(self.rows("SELECT situacao, situacao_basis, closed_on FROM caso WHERE id_case = ?", CASE), [("em_tramitacao", "encerramento", "")])


class StageTests(ConsolidationTestCase):
    def stages(self, case: str) -> list[tuple]:
        return self.rows("SELECT ordem, etapa, alcancada_em, base, id_sei_document FROM caso_etapa WHERE id_case = ? ORDER BY ordem", case)

    def test_an_ordinary_merger_lists_every_stage_of_its_rite_dated_only_where_a_fact_proves_it(self) -> None:
        self.assertEqual(self.stages(CASE), [
            (1, "Autuação", "2026-01-10", "direto", ""), (2, "Edital publicado", None, None, None), (3, "Instrução de mercado", None, None, None),
            (4, "Declaração de complexidade", "2026-02-01", "direto", "11"), (5, "Parecer da SG", "2026-02-01", "indicio", "11"),
            (6, "Decisão da SG", None, None, None), (7, "Distribuição ao relator", None, None, None), (8, "Julgamento no Tribunal", None, None, None),
            (9, "Trânsito em julgado", None, None, None)])

    def test_a_merger_whose_rite_is_unknown_lists_only_the_stages_common_to_both_rites(self) -> None:
        self.assertEqual([row[0] for row in self.stages(OTHER_CASE)], [1, 2, 5, 6, 9])

    def test_a_document_of_the_kind_by_another_author_does_not_reach_the_stage(self) -> None:
        self.rebuild_after(("UPDATE case_timeline_documents SET author_role = 'procuradoria' WHERE source_ref = 'protocol:11'",))
        self.assertEqual(self.stages(CASE)[4], (5, "Parecer da SG", None, None, None))

    def test_a_proving_event_is_preferred_to_an_earlier_document_that_only_suggests_the_stage(self) -> None:
        self.rebuild_after(("UPDATE case_timeline_documents SET document_kind = 'edital', document_date = '2026-01-12' WHERE source_ref = 'protocol:12'",),
                           ("INSERT INTO case_timeline_events (case_id, event_type, occurred_on, date_basis, attribute, from_value, to_value, source_kind, document_ref, page,"
                            " excerpt, trigger_id, trigger_status, evidence_strength, invalidated_by, invalidated_at) VALUES (1, 'edital_publicado', '2026-01-20',"
                            " 'documento', '', '', '', 'titulo_do_documento', 'protocol:11', 0, '', 't', 'observado', 'direto', '', '')",))
        self.assertEqual(self.stages(CASE)[1], (2, "Edital publicado", "2026-01-20", "direto", "11"))


class PanelCaseTests(ConsolidationTestCase):
    def panel(self, columns: str) -> list[tuple]:
        return self.rows(f"SELECT {columns} FROM painel_caso ORDER BY processo")

    def test_a_case_is_known_to_the_dashboard_by_the_number_of_its_principal_process(self) -> None:
        self.assertEqual(self.panel("processo, classe, rito, data_autuacao, ano"),
                         [(PROCESS, "AC", "ordinario", "2026-01-10", 2026), (OTHER_PROCESS, "AC", "", "2026-03-01", 2026)])

    def test_the_duration_is_given_only_for_a_closed_case(self) -> None:
        self.assertEqual(self.panel("situacao, duracao_dias"), [("em_tramitacao", None), ("encerrado", 31)])

    def test_the_status_says_closed_running_or_that_nothing_proves_either(self) -> None:
        # The dashboard falls back to "Em tramitação" when no status comes: every case must bring its own.
        self.assertEqual(self.panel("status"), [("Em tramitação",), ("Encerrado",)])
        self.rebuild_after(("UPDATE case_timeline_case_summary SET phase = NULL WHERE case_id = 1",))
        self.assertEqual(self.rows("SELECT status FROM painel_caso WHERE processo = ?", PROCESS), [("Sem prova de encerramento",)])

    def test_what_no_source_says_is_null_never_zero_or_false(self) -> None:
        self.assertEqual(self.panel("tem_terceiro_interessado, status_prazo, no_prazo, resumo"), [(None, None, None, None)] * 2)

    def test_complexity_and_dee_are_known_or_null(self) -> None:
        self.assertEqual(self.panel("declarado_complexo, dee"), [(1, 0), (None, 0)])

    def test_the_decision_shown_is_the_outcome_in_force_of_the_principal_process(self) -> None:
        self.rebuild_after((_EVENT, ("decisao_superintendencia_geral", "2026-02-01", "", "", "impugnado_ao_tribunal", "protocol:11", 1, "decido pela impugnação")),
                           (_EVENT, ("decisao_tribunal", "2026-02-05", "", "", "aprovado_com_acc", "protocol:12", 1, "Decisão: aprovou-a condicionada")))
        self.assertEqual(self.panel("data_decisao, resultado"), [("2026-02-05", "aprovado_com_acc"), (None, None)])

    def test_a_movement_in_the_dee_marks_the_case(self) -> None:
        self.rebuild_after((_MOVEMENT, (2, 1, "m9", "2026-03-05T09:00:00", "DEE", "Departamento de Estudos Econômicos", "Processo recebido na unidade", "unit_transfer", "")),)
        self.assertEqual(self.panel("dee"), [(0,), (1,)])

    def test_the_lists_name_parties_firms_consultancies_and_the_declared_sector(self) -> None:
        self.assertEqual(self.rows("SELECT lista, nome FROM painel_caso_lista WHERE processo = ? ORDER BY lista, nome", PROCESS),
                         [("consultorias", "LCA Consultores"), ("consultorias", "Outra Consultoria"), ("escritorios", "Banca Exemplo"),
                          ("partes", "Empresa A"), ("partes", "Empresa B"), ("setores", "9319-1/01")])


class CollectionFreshnessTests(ConsolidationTestCase):
    def test_each_process_says_when_its_page_was_read_and_how_many_documents_were_listed_and_downloaded(self) -> None:
        self.rebuild_after(("UPDATE cases SET case_page_captured_at = '1796847326.5' WHERE case_id = 1",))
        self.assertEqual(self.rows("SELECT pagina_lida_em, documentos_listados, documentos_baixados FROM processo WHERE id_sei_process = ?", PROCESS),
                         [("2026-12-09T20:15:26Z", 3, 2)])

    def test_a_process_whose_page_was_never_read_has_no_date(self) -> None:
        self.assertEqual(self.rows("SELECT pagina_lida_em FROM processo WHERE id_sei_process = ?", OTHER_PROCESS), [("",)])


class PanelDocumentTests(ConsolidationTestCase):
    def test_each_document_has_the_category_its_kind_belongs_to_and_an_unknown_kind_is_unclassified(self) -> None:
        # "carta" is no kind of the builder: the seed's letter is unclassified, not guessed from its title.
        self.assertEqual(self.rows("SELECT sei, categoria FROM painel_documento WHERE processo = ? ORDER BY sei", PROCESS),
                         [("10", "manifestacao_das_partes"), ("11", "parecer"), ("12", "nao_classificado")])

    def test_a_document_of_an_annexed_process_is_shown_under_the_case_and_says_its_own_process(self) -> None:
        self.rebuild_after(("UPDATE related_cases SET relation_type = 'annexed' WHERE related_normalized_number = '08700000002202602'",))
        self.assertEqual(self.rows("SELECT processo, processo_origem FROM painel_documento WHERE sei = '20'"), [(PROCESS, OTHER_PROCESS)])


if __name__ == "__main__":
    unittest.main()
