import sqlite3
import unittest

from case_timeline_builder.events.state_as_of import state_as_of
from case_timeline_builder.events.text_rules import TEXT_EVENT_RULES
from case_timeline_builder.extraction.search_scope import OBSERVATION_DOCUMENT_KINDS, PARTICIPATION_DOCUMENT_KINDS
from case_timeline_builder.domain import event_vocabulary as vocabulary
from case_timeline_builder.domain.case_profiles import PROFILES
from case_timeline_builder.triggers import ALL_TRIGGERS
from case_timeline_builder.domain.variables import VARIABLES
from case_timeline_builder.storage.extraction_storage import list_events, replace_case_results
from case_timeline_builder.storage.timeline_tables import ensure_timeline_tables
from case_timeline_extraction_helpers import analyze

SUMMARY_PARECER = "Ementa: Ato de Concentração. Lei nº 12.529/2011. Procedimento Sumário. Requerentes: Exemplo S.A."
ORDINARY_PARECER = "EMENTA: Ato de Concentração. Rito Ordinário. Lei nº 12.529/2011. Exemplo S.A."


def events_of(analysis, event_type):
    return [e for e in analysis.events if e.event_type == event_type]


class TextRuleTests(unittest.TestCase):
    def test_every_sample_matches_its_rule_and_no_negative_does(self) -> None:
        for rule in TEXT_EVENT_RULES:
            for sample in (*rule.real_samples, *rule.synthetic_positives):
                with self.subTest(rule=rule.rule_id, sample=sample):
                    self.assertTrue(rule.matches_sample(sample))
            for sample in rule.negatives:
                with self.subTest(rule=rule.rule_id, negative=sample):
                    self.assertFalse(rule.matches_sample(sample))

    def test_a_rule_without_a_real_sample_is_a_hypothesis(self) -> None:
        by_id = {rule.rule_id: rule for rule in TEXT_EVENT_RULES}
        self.assertEqual(by_id["rito_conversao.explicita"].status.value, "hypothesis")
        self.assertEqual(by_id["rito_adotado.ementa"].status.value, "observed")


class RiteRulePrecisionTests(unittest.TestCase):
    """Findings of the audit of the real excerpts: who wrote the passage decides whether it is the parties' request or the SG's adoption."""

    THIRD_PARTY_PETITION = "Segundo: as Requerentes pleiteiam, nas observações finais do Formulário, o processamento pelo rito ordinário com aprovação. Entendem que o rito ordinário é cabível."
    PRECEDENT_IN_ANNEX = "EMENTA: Ato de Concentração. Rito Sumário. Lei nº 12.529/2011. Precedente citado pela parte."

    def rite_events(self, title, text):
        return [e for e in analyze(((title, "2026-07-20"),), [[text]]).events if e.attribute == "rito" and e.source_kind == "texto_do_documento"]

    def test_a_petition_of_an_interested_third_party_is_not_the_parties_request(self) -> None:
        self.assertEqual(self.rite_events("Petição ANAF / FENAPAF", self.THIRD_PARTY_PETITION), [])

    def test_the_notification_form_is_the_parties_request(self) -> None:
        text = "as Requerentes respeitosamente entendem que a Operação é elegível ao rito ordinário, por não preencher os requisitos"
        self.assertEqual([e.event_type for e in self.rite_events("Formulário de Notificação de AC", text)], ["rito_pedido"])

    def test_an_annex_that_quotes_a_precedent_is_not_the_sgs_adoption(self) -> None:
        self.assertEqual(self.rite_events("Anexo Parecer SG", self.PRECEDENT_IN_ANNEX), [])

    def test_a_case_of_unknown_type_still_reads_the_rite_nothing_is_discarded(self) -> None:
        events = analyze((("Parecer 11", "2026-07-20"),), [[ORDINARY_PARECER]], type_label="Finalístico: Classe Ainda Sem Gatilho").events
        self.assertEqual([(e.event_type, e.to_value) for e in events if e.source_kind == "texto_do_documento"], [("rito_adotado", "ordinario")])

    def test_the_parecer_ementa_is_the_sgs_adoption(self) -> None:
        self.assertEqual([e.event_type for e in self.rite_events("Parecer 11", self.PRECEDENT_IN_ANNEX)], ["rito_adotado"])


class GeneralTextRuleTests(unittest.TestCase):
    """Text rules of every case, whatever its type."""

    def test_a_certificate_of_final_judgment_closes_a_conduct_case_too(self) -> None:
        text = "nesta data transcorreu em branco o prazo, transitando em julgado o Processo Administrativo nº 08700.000001/2020-01"
        events = analyze((("Certidão", "2026-07-20"),), [[text]], type_label="Finalístico: Processo Administrativo").events
        self.assertEqual([e.event_type for e in events if e.source_kind == "texto_do_documento"], ["transito_em_julgado"])

class ConductTextRuleTests(unittest.TestCase):
    """A conduct case reads none of the AC's rite rules."""

    def test_a_rite_ementa_in_a_conduct_case_is_not_a_rite_event(self) -> None:
        """A conduct case (PA) has no rite: a parecer there that quotes a merger's ementa is a citation."""
        events = analyze((("Parecer 11", "2026-07-20"),), [[RiteRulePrecisionTests.PRECEDENT_IN_ANNEX]], type_label="Finalístico: Processo Administrativo").events
        self.assertEqual([e for e in events if e.source_kind == "texto_do_documento"], [])

class ChronologyFromTitlesTests(unittest.TestCase):
    CONDUCT = (("Despacho SG Instauração PP 7", "2021-07-16"), ("Despacho SG Instauração IA 8", "2022-03-10"), ("Despacho SG Instauração PA 24", "2024-11-25"))

    def test_the_class_changes_are_derived_from_the_dated_instaurations_with_the_document_of_each(self) -> None:
        analysis = analyze(self.CONDUCT, type_label="Finalístico: Processo Administrativo")
        changes = [(e.occurred_on, e.from_value, e.to_value, e.source_document_id) for e in events_of(analysis, "classe_convertida")]
        self.assertEqual(changes, [("2022-03-10", "PP", "IA", "1001"), ("2024-11-25", "IA", "PA", "1002")])

    def test_the_first_instauration_is_not_a_conversion(self) -> None:
        analysis = analyze(self.CONDUCT[:1], type_label="Finalístico: Procedimento Preparatório")
        self.assertEqual(events_of(analysis, "classe_convertida"), [])
        self.assertEqual([e.to_value for e in events_of(analysis, "instauracao")], ["PP"])

    def test_closing_and_archiving_titles_carry_the_class_and_the_result(self) -> None:
        titles = (("Despacho SG Arquivamento PP 8", "2022-03-24"), ("Despacho SG Encerramento PA - Condenação 12", "2025-06-30"))
        analysis = analyze(titles, type_label="Finalístico: Processo Administrativo")
        self.assertEqual([(e.event_type, e.attribute, e.to_value) for e in analysis.events if e.event_type in ("arquivamento", "encerramento")],
                         [("arquivamento", "classe", "PP"), ("encerramento", "resultado", "Condenação")])

    def test_the_cadastral_type_is_a_weak_event_dated_at_collection(self) -> None:
        analysis = analyze((), type_label="Finalístico: Ato de Concentração Sumário")
        (event,) = events_of(analysis, "tipo_cadastral_na_coleta")
        self.assertEqual((event.attribute, event.to_value, event.date_basis, event.evidence_strength), ("rito", "sumario", "coleta", "indicio"))

    def test_events_are_ordered_by_date_and_undated_ones_come_last(self) -> None:
        analysis = analyze((("Edital 5", "2021-03-01"), ("Despacho SG Instauração PP 1", "2020-01-01")))
        dates = [e.occurred_on for e in analysis.events if e.event_type in ("edital_publicado", "instauracao")]
        self.assertEqual(dates, ["2020-01-01", "2021-03-01"])


class RiteChangeTests(unittest.TestCase):
    def test_a_summary_case_that_becomes_ordinary_gets_a_dated_conversion_pointing_to_the_later_document(self) -> None:
        analysis = analyze((("Parecer 10", "2021-01-10"), ("Parecer 11", "2021-06-20")), [[SUMMARY_PARECER], [ORDINARY_PARECER]])
        (change,) = events_of(analysis, "rito_convertido")
        self.assertEqual((change.occurred_on, change.from_value, change.to_value, change.source_document_id, change.source_kind),
                         ("2021-06-20", "sumario", "ordinario", "1001", "derivado"))

    def test_the_same_rite_in_two_documents_is_no_conversion(self) -> None:
        analysis = analyze((("Parecer 10", "2021-01-10"), ("Parecer 11", "2021-06-20")), [[ORDINARY_PARECER], [ORDINARY_PARECER]])
        self.assertEqual(events_of(analysis, "rito_convertido"), [])

    def test_an_explicit_conversion_in_a_despacho_is_read_with_from_and_to(self) -> None:
        text = "Determino a conversão do rito sumário para o ordinário, nos termos da Resolução."
        analysis = analyze((("Despacho SG 55", "2021-03-03"),), [[text]])
        (event,) = events_of(analysis, "rito_convertido")
        self.assertEqual((event.from_value, event.to_value, event.source_kind, event.trigger_status), ("sumario", "ordinario", "texto_do_documento", "hypothesis"))

    def test_the_rite_asked_by_the_requerentes_is_not_the_rite_adopted(self) -> None:
        text = "As Requerentes respeitosamente entendem que a Operação é elegível ao rito ordinário."
        analysis = analyze((("Notificação", "2026-04-30"),), [[text]])
        self.assertEqual([(e.event_type, e.to_value) for e in analysis.events if e.attribute == "rito" and e.source_kind == "texto_do_documento"],
                         [("rito_pedido", "ordinario")])

    def test_complexity_is_read_from_the_despacho_that_declares_it_not_from_one_that_cites_it(self) -> None:
        declares = "Com fulcro na Lei, declarar o Ato de Concentração nº 08700.000726/2021-08 complexo, e determinar diligências."
        cites = "em consonância com o Despacho 1056/2021, que declarou o caso complexo e determinou a realização de diligências."
        analysis = analyze((("Despacho SG 1056", "2021-07-23"), ("Despacho SG 1582", "2021-10-26")), [[declares], [cites]])
        self.assertEqual([e.occurred_on for e in events_of(analysis, "complexidade_declarada")], ["2021-07-23"])

    def test_a_cancelled_document_keeps_its_event_marked_and_no_change_is_derived_from_it(self) -> None:
        from case_timeline_builder.events.chronology import build_chronology
        from case_timeline_extraction_helpers import case_with
        from case_timeline_builder.extraction.case_documents import read_documents
        case, read_text = case_with((("Parecer 10", "2021-01-10"), ("Parecer 11", "2021-06-20")), [[SUMMARY_PARECER], [ORDINARY_PARECER]])
        documents = read_documents(case, frozenset({"parecer"}), read_text)
        events = build_chronology(case, documents, "ac", {"1001": ("movement:9", "2021-07-01")})
        self.assertTrue(all(e.is_invalidated for e in events if e.source_document_id == "1001"))
        self.assertEqual([e for e in events if e.event_type == "rito_convertido"], [])


class StateAsOfTests(unittest.TestCase):
    def rows(self):
        analysis = analyze((("Despacho SG Instauração PP 1", "2021-02-04"), ("Despacho SG Instauração IA 8", "2021-03-10"), ("Despacho SG Instauração PA 2", "2024-11-25")),
                           type_label="Finalístico: Processo Administrativo")
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.executescript("CREATE TABLE cases (case_id INTEGER PRIMARY KEY, formatted_number TEXT, normalized_number TEXT);"
                           "INSERT INTO cases VALUES (1, '08700.000001/2026-00', '08700000001202600');")
        ensure_timeline_tables(conn)
        conn.execute("INSERT INTO case_timeline_builds (build_id, started_at, logic_hash, logic_version) VALUES ('b', 'now', 'h', '1')")
        replace_case_results(conn, "b", 1, analysis)
        return conn, list_events(conn)

    def test_the_class_in_force_changes_with_the_date_asked(self) -> None:
        _, rows = self.rows()
        classes = {day: state_as_of(rows, day)["classe"]["valor"] for day in ("2021-02-05", "2021-03-10", "2025-01-01")}
        self.assertEqual(classes, {"2021-02-05": "PP", "2021-03-10": "IA", "2025-01-01": "PA"})

    def test_before_the_first_fact_nothing_is_claimed_and_the_collection_type_is_not_projected_backwards(self) -> None:
        _, rows = self.rows()
        self.assertIsNone(state_as_of(rows, "2020-01-01")["classe"])

    def test_after_the_archiving_the_phase_is_closed_and_a_new_instauracao_reopens_it(self) -> None:
        analysis = analyze((("Despacho SG Instauração PP 1", "2021-02-04"), ("Despacho SG Arquivamento PP 8", "2022-03-24"), ("Despacho SG Instauração IA 3", "2023-01-10")))
        connection = sqlite3.connect(":memory:")
        connection.row_factory = sqlite3.Row
        connection.executescript("CREATE TABLE cases (case_id INTEGER PRIMARY KEY, formatted_number TEXT, normalized_number TEXT);"
                                 "INSERT INTO cases VALUES (1, '08700.000001/2026-00', '08700000001202600');")
        ensure_timeline_tables(connection)
        connection.execute("INSERT INTO case_timeline_builds (build_id, started_at, logic_hash, logic_version) VALUES ('b', 'now', 'h', '1')")
        replace_case_results(connection, "b", 1, analysis)
        rows = list_events(connection)
        phases = {day: (state_as_of(rows, day)["fase"] or {}).get("valor") for day in ("2021-06-01", "2022-03-24", "2022-12-31", "2023-02-01")}
        self.assertEqual(phases, {"2021-06-01": "aberta", "2022-03-24": "encerrada", "2022-12-31": "encerrada", "2023-02-01": "aberta"})
        self.assertEqual(state_as_of(rows, "2022-12-31")["fase"]["pelo_evento"], "arquivamento")

    def test_rebuilding_a_case_does_not_duplicate_events_that_have_no_document(self) -> None:
        connection, rows = self.rows()
        replace_case_results(connection, "b", 1, analyze((("Despacho SG Instauração PP 1", "2021-02-04"),), type_label="Finalístico: Processo Administrativo"))
        replace_case_results(connection, "b", 1, analyze((("Despacho SG Instauração PP 1", "2021-02-04"),), type_label="Finalístico: Processo Administrativo"))
        types = [r["event_type"] for r in list_events(connection)]
        self.assertEqual(sorted(types), ["instauracao", "tipo_cadastral_na_coleta"])

    def test_the_stored_events_all_point_to_an_existing_document(self) -> None:
        connection, _ = self.rows()
        self.assertEqual(connection.execute("PRAGMA foreign_key_check").fetchall(), [])
        self.assertTrue(connection.execute("SELECT COUNT(*) FROM v_case_timeline_class_history").fetchone()[0] >= 3)


class EventVocabularyTests(unittest.TestCase):
    """A state is read from named events: if a name is renamed in one place only, these fail instead of the state going silent."""

    def declared_event_types(self) -> set[str]:
        from_triggers = {fill.event_type for trigger in ALL_TRIGGERS for fill in trigger.events}
        from_rules = {rule.event_type for rule in TEXT_EVENT_RULES}
        from_derivation = {vocabulary.CLASS_CHANGED, vocabulary.RITE_CHANGED}
        return from_triggers | from_rules | from_derivation

    def test_every_event_the_states_are_read_from_is_produced_by_a_trigger_a_rule_or_a_derivation(self) -> None:
        evidence = (*vocabulary.CLASS_EVIDENCE, *vocabulary.RITE_EVIDENCE, *vocabulary.COMPLEXITY_EVIDENCE)
        needed = {event_type for tier in evidence for event_type in tier}
        self.assertEqual(needed - self.declared_event_types(), set())

    def test_the_chain_derivations_start_from_events_that_triggers_and_rules_declare(self) -> None:
        installed = {fill.event_type for t in ALL_TRIGGERS for fill in t.events}
        self.assertIn(vocabulary.CLASS_INSTALLED, installed)
        self.assertIn(vocabulary.RITE_ADOPTED, {rule.event_type for rule in TEXT_EVENT_RULES})


class ProfileCoverageTests(unittest.TestCase):
    def test_every_profile_appears_in_every_per_profile_mapping(self) -> None:
        for profile in PROFILES:
            with self.subTest(profile=profile):
                self.assertIn(profile, OBSERVATION_DOCUMENT_KINDS)
                self.assertIn(profile, PARTICIPATION_DOCUMENT_KINDS)

    def test_a_conduct_variable_applies_to_each_stage_of_conduct(self) -> None:
        by_key = {v.key: v for v in VARIABLES}
        self.assertTrue({"pp", "ia", "pa"} <= set(by_key["representadas"].applies_to))


if __name__ == "__main__":
    unittest.main()
