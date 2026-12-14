import tempfile
import unittest
from pathlib import Path

from case_timeline_builder.domain.editable_tables import EditableTableError
from case_timeline_builder.events.text_rule_catalog import load_text_rules

RULE_HEADER = "regra;evento;atributo;perfis;rito_vigente;tipos_de_documento;padrao;grupo_do_valor;valor;valor_anterior;premissas;justificativa\n"
ASKED_RITE = 'rito_pedido.frase;rito_pedido;rito;ac;qualquer;formulario_notificacao|notificacao;"requer\\w*[^.]{0,40}?\\brito\\s+(?P<rito>sumario|ordinario)\\b";rito;;;P-29|P-31;É pedido.\n'
SAMPLE_HEADER = "regra;tipo;texto\n"


class TextRuleCatalogTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.rules_file = Path(folder.name) / "sinais_de_texto.csv"
        self.samples_file = Path(folder.name) / "amostras_de_sinais.csv"

    def load(self, rules: str, samples: str = SAMPLE_HEADER):
        self.rules_file.write_text(rules, encoding="utf-8")
        self.samples_file.write_text(samples, encoding="utf-8")
        return load_text_rules(self.rules_file, self.samples_file)

    def assert_refused(self, message: str, rules: str, samples: str = SAMPLE_HEADER) -> None:
        with self.assertRaisesRegex(EditableTableError, message):
            self.load(rules, samples)

    def test_a_row_becomes_a_rule_with_its_document_kinds_premises_and_samples(self) -> None:
        (rule,) = self.load(RULE_HEADER + ASKED_RITE, SAMPLE_HEADER + "rito_pedido.frase;real;as Partes requerem o rito sumário\n"
                            "rito_pedido.frase;negativa;O rito sumário aplica-se às operações do art. 8º.\n")
        self.assertEqual((rule.rule_id, rule.event_type, rule.attribute, rule.document_kinds, rule.to_group, rule.premises),
                         ("rito_pedido.frase", "rito_pedido", "rito", ("formulario_notificacao", "notificacao"), "rito", ("P-29", "P-31")))
        self.assertEqual((rule.real_samples, rule.negatives), (("as Partes requerem o rito sumário",), ("O rito sumário aplica-se às operações do art. 8º.",)))
        self.assertEqual(rule.status.value, "observado")

    def test_a_rule_reads_only_cases_of_its_profiles(self) -> None:
        (rule,) = self.load(RULE_HEADER + ASKED_RITE)
        self.assertEqual(rule.profiles, ("ac",))
        self.assertTrue(rule.applies_to_profile("ac"))
        self.assertFalse(rule.applies_to_profile("pa"))

    def test_todos_makes_a_rule_read_every_profile(self) -> None:
        (rule,) = self.load(RULE_HEADER + ASKED_RITE.replace(";rito;ac;qualquer;", ";rito;todos;qualquer;"))
        self.assertTrue(all(rule.applies_to_profile(profile) for profile in ("ac", "pa", "desconhecido")))

    def test_an_unknown_profile_is_refused(self) -> None:
        self.assert_refused(r"linha 2: .*perfil 'cartel'", RULE_HEADER + ASKED_RITE.replace(";rito;ac;qualquer;", ";rito;ac|cartel;qualquer;"))

    def test_a_rule_without_profiles_is_refused(self) -> None:
        self.assert_refused(r"linha 2: .*perfis", RULE_HEADER + ASKED_RITE.replace(";rito;ac;qualquer;", ";rito;;qualquer;"))

    def test_qualquer_makes_a_rule_read_whatever_rite_the_case_is_in(self) -> None:
        (rule,) = self.load(RULE_HEADER + ASKED_RITE)
        self.assertTrue(all(rule.reads_in_rite(state) for state in ("sem_prova", "sumario", "ordinario")))

    def test_a_rule_can_be_limited_to_the_rites_where_its_fact_can_still_happen(self) -> None:
        (rule,) = self.load(RULE_HEADER + ASKED_RITE.replace(";qualquer;", ";sem_prova|sumario;"))
        self.assertEqual((rule.reads_in_rite("sumario"), rule.reads_in_rite("ordinario")), (True, False))

    def test_an_unknown_rite_state_is_refused(self) -> None:
        self.assert_refused(r"linha 2: .*rito vigente 'complexo'", RULE_HEADER + ASKED_RITE.replace(";qualquer;", ";complexo;"))

    def test_a_rule_without_a_rite_state_is_refused(self) -> None:
        self.assert_refused(r"linha 2: .*rito_vigente", RULE_HEADER + ASKED_RITE.replace(";qualquer;", ";;"))

    def test_a_rule_with_only_synthetic_samples_is_a_hypothesis(self) -> None:
        (rule,) = self.load(RULE_HEADER + ASKED_RITE, SAMPLE_HEADER + "rito_pedido.frase;sintetica;requer o rito ordinário\n")
        self.assertEqual(rule.status.value, "hipotese")

    def test_a_real_sample_the_rule_does_not_match_is_refused_naming_its_line(self) -> None:
        self.assert_refused(r"amostras_de_sinais.csv, linha 2: .*não casa", RULE_HEADER + ASKED_RITE, SAMPLE_HEADER + "rito_pedido.frase;real;o rito foi mantido\n")

    def test_a_negative_the_rule_matches_is_refused(self) -> None:
        self.assert_refused(r"linha 2: .*negativa casa", RULE_HEADER + ASKED_RITE, SAMPLE_HEADER + "rito_pedido.frase;negativa;requer o rito sumário\n")

    def test_a_sample_of_a_rule_that_does_not_exist_is_refused(self) -> None:
        self.assert_refused(r"linha 2: .*regra 'rito_x' não existe", RULE_HEADER + ASKED_RITE, SAMPLE_HEADER + "rito_x;real;requer o rito sumário\n")

    def test_an_unknown_sample_kind_is_refused(self) -> None:
        self.assert_refused(r"linha 2: .*tipo", RULE_HEADER + ASKED_RITE, SAMPLE_HEADER + "rito_pedido.frase;talvez;requer o rito sumário\n")

    def test_an_event_outside_the_vocabulary_is_refused(self) -> None:
        self.assert_refused(r"sinais_de_texto.csv, linha 2: .*evento 'rito_sugerido'", RULE_HEADER + ASKED_RITE.replace(";rito_pedido;", ";rito_sugerido;"))

    def test_a_decision_with_an_outcome_outside_the_closed_list_is_refused(self) -> None:
        decision = 'resultado.x;decisao_tribunal;;todos;qualquer;certidao_julgamento;"decisao\\s*:";;condenado;;P-21;Erro de grafia.\n'
        self.assert_refused(r"linha 2: .*resultado 'condenado'", RULE_HEADER + decision)

    def test_a_decision_must_give_its_outcome_as_a_value_not_a_captured_group(self) -> None:
        decision = 'resultado.x;decisao_tribunal;;todos;qualquer;certidao_julgamento;"decisao\\s*:(?P<r>\\w+)";r;;;P-21;Grupo.\n'
        self.assert_refused(r"linha 2: .*resultado", RULE_HEADER + decision)

    def test_a_pattern_that_does_not_compile_is_refused(self) -> None:
        self.assert_refused(r"linha 2: .*padrão", RULE_HEADER + ASKED_RITE.replace("(?P<rito>", "(?P<rito"))

    def test_a_value_group_missing_from_the_pattern_is_refused(self) -> None:
        self.assert_refused(r"linha 2: .*grupo 'valor'", RULE_HEADER + ASKED_RITE.replace(";rito;;;", ";valor;;;"))

    def test_a_rule_must_give_a_value_or_a_group(self) -> None:
        self.assert_refused(r"linha 2: .*valor", RULE_HEADER + ASKED_RITE.replace(";rito;;;", ";;;;"))

    def test_a_rule_needs_document_kinds_to_keep_the_search_narrow(self) -> None:
        self.assert_refused(r"linha 2: .*tipos_de_documento", RULE_HEADER + ASKED_RITE.replace("formulario_notificacao|notificacao", ""))

    def test_two_rules_with_the_same_name_are_refused(self) -> None:
        self.assert_refused(r"linha 3: .*rito_pedido.frase.*mais de uma vez", RULE_HEADER + ASKED_RITE + ASKED_RITE)


class PackagedCatalogTests(unittest.TestCase):
    def test_the_packaged_rules_load_in_file_order(self) -> None:
        from case_timeline_builder.events.text_rules import TEXT_EVENT_RULES
        self.assertEqual(TEXT_EVENT_RULES[0].rule_id, "rito_pedido.frase")
        self.assertIn("transito_em_julgado.certidao", {rule.rule_id for rule in TEXT_EVENT_RULES})


if __name__ == "__main__":
    unittest.main()
