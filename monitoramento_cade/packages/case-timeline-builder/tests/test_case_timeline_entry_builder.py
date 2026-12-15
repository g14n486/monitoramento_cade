import unittest
from dataclasses import replace

from case_timeline_builder.entries.entry_builder import BUILDER_NAME, build_timeline_entries
from case_timeline_builder.domain.timeline_entry import FILLED, TO_FILL
from case_timeline_builder.domain.trigger import TriggerStatus
from case_timeline_fixtures import AC_SUMARIO_LABEL, INQUERITO_LABEL, real_case, synthetic_case


def entries_for(case, variable: str = "", status: str = ""):
    built = build_timeline_entries(case)
    return [e for e in built.entries if (not variable or e.variable == variable) and (not status or e.status == status)]


class FilledFromMetadataTests(unittest.TestCase):
    def test_the_cadastral_type_fills_class_nature_and_rite_dated_at_collection_because_sei_keeps_no_type_history(self) -> None:
        entries = {e.variable: e for e in entries_for(synthetic_case(), status=FILLED) if e.source_kind == "tipo_cadastral"}
        self.assertEqual(entries["classe_processual"].value, {"classe": "AC"})
        self.assertEqual(entries["natureza"].value, {"natureza": "ato_de_concentracao"})
        self.assertEqual(entries["rito"].value, {"rito": "ordinario"})
        self.assertEqual((entries["rito"].effective_date, entries["rito"].date_basis, entries["rito"].filled_by), ("2026-05-10", "coleta", BUILDER_NAME))

    def test_a_movement_fills_the_variable_it_names_with_the_captured_values(self) -> None:
        case = synthetic_case(movements=(("Anexado ao processo 08700.001354/2020-48", "2026-07-01T09:00:00"),))
        (situacao,) = entries_for(case, "situacao_de_tramitacao")
        (vinculo,) = entries_for(case, "processos_vinculados")
        self.assertEqual(situacao.value, {"situacao": "anexado", "destino": "08700.001354/2020-48"})
        self.assertEqual(vinculo.value, {"relacao": "anexado_a", "processo": "08700.001354/2020-48"})
        self.assertEqual((situacao.status, situacao.effective_date, situacao.date_basis), (FILLED, "2026-07-01T09:00:00", "andamento"))

    def test_a_restricted_document_move_feeds_both_the_links_and_the_restricted_access_variables(self) -> None:
        case = synthetic_case(movements=(("Documento 12 (Petição) movido para o processo 08700.004007/2026-62. Documento restrito", "2026-06-01T10:00:00"),))
        self.assertEqual(len(entries_for(case, "processos_vinculados")), 1)
        self.assertEqual(entries_for(case, "acesso_restrito")[0].value["sinal"], "documento_restrito_movido")

    def test_the_unit_of_the_movement_is_part_of_the_value_when_the_trigger_asks_for_it(self) -> None:
        case = synthetic_case(movements=(("Conclusão do processo na unidade", "2026-06-01T10:00:00", "CGAA5"),))
        (entry,) = entries_for(case, "conclusao_e_reabertura_na_unidade")
        self.assertEqual(entry.value, {"evento": "concluido", "unidade": "CGAA5"})


class ToFillFromSourceDocumentsTests(unittest.TestCase):
    def test_a_specific_document_becomes_a_to_fill_row_for_each_variable_that_reads_it(self) -> None:
        case = synthetic_case(titles=(("Despacho SG 840", "2026-05-02"),))
        rows = {e.variable: e for e in entries_for(case, status=TO_FILL)}
        self.assertEqual(set(rows), {"rito", "complexidade"})
        row = rows["rito"]
        self.assertEqual((row.value, row.filled_by, row.source_kind, row.source_title, row.document_kind),
                         (None, "", "titulo_do_documento", "Despacho SG 840", "despacho_sg"))
        self.assertEqual((row.source_document_id, row.effective_date, row.date_basis), ("1000", "2026-05-02", "documento"))

    def test_variables_that_do_not_apply_to_the_profile_get_no_rows(self) -> None:
        case = synthetic_case(type_label=INQUERITO_LABEL, titles=(("Despacho SG 1", "2026-05-02"),))
        variables = {e.variable for e in entries_for(case, status=TO_FILL)}
        self.assertIn("representadas", variables)
        self.assertNotIn("rito", variables)
        self.assertNotIn("complexidade", variables)

    def test_representation_documents_all_feed_the_lawyers_and_firms_variable(self) -> None:
        case = synthetic_case(titles=(("Procuração", "2026-05-01"), ("Substabelecimento", "2026-05-02"), ("Renúncia", "2026-05-03")))
        kinds = [e.document_kind for e in entries_for(case, "advogados_e_escritorios")]
        self.assertEqual(kinds, ["procuracao", "substabelecimento", "renuncia"])

    def test_a_document_that_feeds_no_variable_creates_no_row_but_is_still_recognized(self) -> None:
        built = build_timeline_entries(synthetic_case(titles=(("Anexo Doc. 10", "2026-05-01"),)))
        self.assertFalse([e for e in built.entries if e.source_title == "Anexo Doc. 10"])
        self.assertEqual(built.unrecognized_records, ())

    def test_a_more_specific_trigger_replaces_the_generic_one(self) -> None:
        case = synthetic_case(type_label=INQUERITO_LABEL, titles=(("Despacho SG Instauração IA", "2026-05-02"),))
        kinds = {e.document_kind for e in entries_for(case, status=TO_FILL)}
        self.assertEqual(kinds, {"despacho_instauracao"})

    def test_the_rite_history_of_a_case_that_may_have_turned_ordinary_lists_the_conversion_document_to_read(self) -> None:
        case = synthetic_case(type_label=AC_SUMARIO_LABEL, titles=(("Despacho SG Conversão de Rito", "2026-06-01"),))
        rows = {(e.status, e.document_kind or "tipo_cadastral") for e in entries_for(case, "rito")}
        self.assertEqual(rows, {(FILLED, "tipo_cadastral"), (TO_FILL, "despacho_conversao")})


class TraceabilityTests(unittest.TestCase):
    def test_a_hypothesis_trigger_says_so_on_every_row_it_produces(self) -> None:
        (row,) = entries_for(synthetic_case(titles=(("Despacho de Complexidade", "2026-06-01"),)), "complexidade")
        self.assertEqual((row.trigger_id, row.trigger_status), ("document_title.despacho_complexidade", TriggerStatus.HYPOTHESIS.value))

    def test_an_observed_trigger_carries_the_exact_matched_text(self) -> None:
        (row,) = entries_for(synthetic_case(titles=(("Procuração (Exemplo)", "2026-05-01"),)), "advogados_e_escritorios")
        self.assertEqual((row.trigger_status, row.matched_text), (TriggerStatus.OBSERVED.value, "Procuração"))

    def test_a_document_without_its_own_date_uses_the_filing_date_and_says_so(self) -> None:
        case = synthetic_case(titles=(("Procuração", ""),), registration_date="2026-04-30")
        case = replace(case, protocols=tuple(replace(p, registration_date="2026-05-03") for p in case.protocols))
        (row,) = entries_for(case, "advogados_e_escritorios")
        self.assertEqual((row.effective_date, row.date_basis), ("2026-05-03", "juntada"))

    def test_evidence_no_trigger_recognizes_is_reported(self) -> None:
        built = build_timeline_entries(synthetic_case(titles=(("Título Inédito", "2026-05-01"),)))
        self.assertEqual([r.text for r in built.unrecognized_records], ["Título Inédito"])

    def test_entries_are_ordered_by_variable_then_date(self) -> None:
        case = synthetic_case(titles=(("Procuração", "2026-06-01"), ("Procuração", "2026-05-01")))
        dates = [e.effective_date for e in entries_for(case, "advogados_e_escritorios")]
        self.assertEqual(dates, sorted(dates))


class CancellationTests(unittest.TestCase):
    def test_entries_from_a_cancelled_document_are_invalidated_from_the_cancellation_date(self) -> None:
        case = synthetic_case(titles=(("Procuração", "2026-05-01"),),
                              movements=(("Cancelado documento 1000 (Procuração). Erro material", "2026-06-01T10:00:00"),))
        (row,) = entries_for(case, "advogados_e_escritorios")
        self.assertEqual((row.invalidated_by, row.invalidated_at), ("movement:m0", "2026-06-01T10:00:00"))

    def test_the_cancellation_record_itself_is_never_invalidated(self) -> None:
        case = synthetic_case(movements=(("Cancelado documento 1000 (Procuração). Erro", "2026-06-01T10:00:00"),))
        (row,) = entries_for(case, "documentos_cancelados")
        self.assertEqual((row.value, row.invalidated_by), ({"documento": "1000"}, ""))

    def test_a_cancelled_flag_on_the_protocol_list_also_invalidates_without_a_date(self) -> None:
        case = synthetic_case(titles=(("Procuração", "2026-05-01"),), cancelled=True)
        (row,) = entries_for(case, "advogados_e_escritorios")
        self.assertEqual((row.invalidated_by, row.invalidated_at), ("protocol:1000", ""))


class RealCaseTests(unittest.TestCase):
    """Public case 08700.003978/2026-95. A failure here is a trigger bug, not a data gap."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.case = real_case()
        cls.built = build_timeline_entries(cls.case)

    def rows(self, variable: str, status: str = ""):
        return [e for e in self.built.entries if e.variable == variable and (not status or e.status == status)]

    def test_class_nature_and_rite_come_from_the_cadastral_type(self) -> None:
        self.assertEqual(self.rows("classe_processual")[0].value, {"classe": "AC"})
        self.assertEqual(self.rows("rito", FILLED)[0].value, {"rito": "ordinario"})

    def test_the_rite_variable_lists_the_dispatches_that_may_have_changed_it(self) -> None:
        titles = [e.source_title for e in self.rows("rito", TO_FILL)]
        self.assertIn("Despacho Decisório 412", titles)
        self.assertTrue(any(t.startswith("Despacho SG") for t in titles))
        self.assertTrue(any(t.startswith("Edital") for t in titles))

    def test_every_power_of_attorney_document_is_a_row_to_fill(self) -> None:
        procuracoes = [e for e in self.rows("advogados_e_escritorios") if e.document_kind == "procuracao"]
        self.assertEqual(len(procuracoes), 44)
        self.assertTrue(all(e.status == TO_FILL and e.value is None for e in procuracoes))

    def test_both_restricted_appendices_are_linked_and_flagged_as_restricted_access(self) -> None:
        linked = {e.value["processo"] for e in self.rows("processos_vinculados") if e.value["relacao"] == "apartado_restrito"}
        self.assertEqual(linked, {"08700.004007/2026-62", "08700.008683/2026-13"})
        signals = {e.value["sinal"] for e in self.rows("acesso_restrito")}
        self.assertTrue({"apartado_restrito", "registro_restrito"} <= signals)

    def test_the_two_cancellations_only_the_movements_show_are_recorded(self) -> None:
        self.assertEqual(len(self.rows("documentos_cancelados")), 2)

    def test_external_access_and_filers_are_filled_from_movements(self) -> None:
        self.assertEqual(len(self.rows("acessos_externos")), 5)
        self.assertEqual(len(self.rows("protocolantes_externos")), 23)

    def test_the_trigger_list_recognizes_the_whole_case(self) -> None:
        self.assertLessEqual(len(self.built.unrecognized_records), (len(self.case.protocols) + len(self.case.movements)) * 0.15)


if __name__ == "__main__":
    unittest.main()
