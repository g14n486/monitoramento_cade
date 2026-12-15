"""The screen tables (``tela_*``): what the dashboard reads, written by ``build`` into the consolidated base itself.

There is no copy: the dashboard's server opens consolidado.sqlite3 read-only. The ``tela_*`` tables hold what it shows ready to
read (the case rows with the columns it filters on, one name per row, the report already counted, the dossier of each case) and
without the people's logins and e-mails, which the consolidation tables keep whole. Each lookup by case uses an index.
"""

import json
import unittest

from case_consolidation.screen.schema import SCREEN_CONTRACT
from case_consolidation.screen.text import redact_movement, search_text
from test_consolidation import PROCESS, ConsolidationTestCase
from test_painel import _MOVEMENT, MOVEMENTS

EXTERNAL_ACCESS = (_MOVEMENT, (1, 4, "m6", "2026-03-04T08:00:00", "SG", "Superintendência",
                               "Disponibilizado acesso externo para Fulana de Tal (fulana@banca.com.br) até 19/10/2034 (5000 dias).", "other", ""))


class SearchTextTests(unittest.TestCase):
    def test_search_text_normalizes_as_the_dashboard_does_and_keeps_the_number_searchable(self) -> None:
        self.assertEqual(search_text("08700.000001/2026-01", "Ação São João S.A."), "08700 000001 2026 01 08700000001202601 acao sao joao s a")

    def test_the_login_of_who_signed_is_left_out(self) -> None:
        self.assertEqual(redact_movement("Assinado Documento 0210947 (Nota Técnica 24) por fulano.tal"), "Assinado Documento 0210947 (Nota Técnica 24)")

    def test_the_name_and_e_mail_of_who_got_external_access_are_left_out(self) -> None:
        self.assertEqual(redact_movement("Disponibilizado acesso externo para Fulana de Tal (fulana@banca.com.br) até 19/10/2034 (5000 dias)."),
                         "Disponibilizado acesso externo até 19/10/2034 (5000 dias).")

    def test_any_other_e_mail_is_left_out(self) -> None:
        self.assertEqual(redact_movement("Resposta enviada a contato@empresa.com.br"), "Resposta enviada a [e-mail omitido]")


class ScreenTestCase(ConsolidationTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.rebuild_after(*MOVEMENTS, EXTERNAL_ACCESS)

    def record(self, number: str) -> dict:
        return json.loads(self.rows("SELECT registro FROM tela_caso WHERE processo = ?", number)[0][0])

    def section(self, name: str) -> dict:
        return {label: json.loads(value) for label, value in self.rows("SELECT rotulo, valor FROM tela_relatorio WHERE secao = ? ORDER BY ordem", name)}

    def indexes_led_by(self, table: str, column: str) -> list[str]:
        """The indexes (or the primary key) of ``table`` whose first column is ``column``: what a lookup by it can use whatever the size."""
        return [name for (_, name, *_) in self.rows(f"PRAGMA index_list({table})")
                if self.rows(f"PRAGMA index_info({name})")[0][2] == column]


class ScreenContractTests(ScreenTestCase):
    def test_the_base_says_which_screen_contract_it_follows_and_when_it_was_written(self) -> None:
        meta = dict(self.rows("SELECT chave, valor FROM tela_meta"))
        self.assertEqual(meta["contrato"], SCREEN_CONTRACT)
        self.assertIn("data_extracao", meta)
        self.assertRegex(meta["gerado_em"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

    def test_the_columns_the_dashboard_filters_on_are_real_columns(self) -> None:
        row = self.rows("SELECT ano, classe, rito, situacao, declarado_complexo, com_parecer_economico, tem_terceiro_interessado, dee"
                        " FROM tela_caso WHERE processo = ?", PROCESS)[0]
        self.assertEqual(row, (2026, "ac", "ordinario", "em_tramitacao", 1, 1, None, 0))

    def test_lists_are_names_one_per_row(self) -> None:
        names = self.rows("SELECT tipo, nome FROM tela_caso_nome WHERE processo = ? ORDER BY tipo, nome", PROCESS)
        self.assertEqual(names, [("consultoria", "LCA Consultores"), ("consultoria", "Outra Consultoria"), ("escritorio", "Banca Exemplo"),
                                 ("setor", "Artes, cultura, esporte e recreação")])

    def test_the_case_record_has_the_fields_of_a_case_row_and_null_where_nothing_says(self) -> None:
        record = self.record(PROCESS)
        self.assertEqual((record["classe"], record["status"], record["duracao_dias"], record["no_prazo"], record["resumo"], record["indexed_documents"]),
                         ("ac", "Em tramitação", None, None, None, 3))
        self.assertEqual(record["partes"], ["Empresa A", "Empresa B"])
        self.assertNotIn("dossie", record)

    def test_the_search_column_holds_the_number_and_the_parties(self) -> None:
        search = self.rows("SELECT busca FROM tela_caso WHERE processo = ?", PROCESS)[0][0]
        self.assertIn("08700 000001 2026 01 08700000001202601", search)
        self.assertIn("empresa a", search)


class ScreenDossierTests(ScreenTestCase):
    def test_documents_come_with_their_category_label(self) -> None:
        self.assertEqual(self.rows("SELECT sei, categoria FROM tela_documento WHERE processo = ? ORDER BY data, sei", PROCESS),
                         [("10", "Manifestação das partes"), ("11", "Parecer"), ("12", "Não classificado")])

    def test_the_movements_are_the_real_ones_newest_first(self) -> None:
        dates = self.rows("SELECT data FROM tela_andamento WHERE processo = ? ORDER BY data DESC, ordem DESC", PROCESS)
        self.assertEqual([d for (d,) in dates], ["2026-03-04T08:00:00", "2026-03-03T08:00:00", "2026-01-10T10:00:00", "2026-01-10T09:00:00"])

    def test_the_screen_leaves_out_who_got_external_access_and_the_consolidation_keeps_it(self) -> None:
        shown = self.rows("SELECT descricao FROM tela_andamento WHERE processo = ? AND data = '2026-03-04T08:00:00'", PROCESS)
        self.assertEqual(shown, [("Disponibilizado acesso externo até 19/10/2034 (5000 dias).",)])
        kept = self.rows("SELECT descricao FROM processo_andamento WHERE descricao LIKE '%fulana@banca.com.br%'")
        self.assertEqual(len(kept), 1)

    def test_a_stage_is_reached_with_its_date_or_has_no_record(self) -> None:
        stages = self.rows("SELECT titulo, data, situacao FROM tela_etapa WHERE processo = ? ORDER BY ordem", PROCESS)
        self.assertEqual(stages[:2], [("Autuação", "2026-01-10", "alcancada"), ("Edital publicado", None, "sem_registro")])

    def test_each_table_read_by_case_has_an_index_led_by_the_case(self) -> None:
        for table in ("tela_caso", "tela_documento", "tela_andamento", "tela_etapa", "tela_evento", "tela_caso_nome"):
            with self.subTest(table=table):
                self.assertTrue(self.indexes_led_by(table, "processo"))


class ScreenReportTests(ScreenTestCase):
    def test_the_base_counts_processes_and_listed_documents(self) -> None:
        base = self.section("base")
        self.assertEqual((base["processos"], base["linhas"]), (2, 4))

    def test_cases_by_year_and_class_count_the_collected_base(self) -> None:
        self.assertEqual(self.section("universo"), {"2026": {"total": 2, "ac_sumario": 0, "ac_ordinario": 1, "ia": 0, "pa": 0, "complexos": 1, "outros": 1}})

    def test_the_situation_by_class_keeps_the_cases_nothing_proves_apart(self) -> None:
        self.assertEqual(self.section("situacao_classe")["2026"]["ac_ordinario"], {"encerrado": 0, "em_tramitacao": 1, "sem_prova": 0})

    def test_each_consultancy_counts_the_cases_it_advised_in_the_year(self) -> None:
        annual = self.section("atuacao_filtros")["todos__todos"]["anual"]
        self.assertEqual(annual, {"2026": {"n_processos": 1, "atores": [{"ator": "LCA Consultores", "n": 1}, {"ator": "Outra Consultoria", "n": 1}]}})

    def test_durations_are_given_with_their_number_and_never_a_deadline_rate(self) -> None:
        overall = self.section("prazos_analise")["indicadores"]["todos_todos"]
        self.assertEqual((overall["n_total"], overall["n_com_decisao"], overall["mediana_dias"], overall["taxa_no_prazo"]), (2, 1, 31, None))

    def test_the_method_explains_what_the_counts_cover(self) -> None:
        self.assertIn("universo", self.section("metodologia_contagem"))


if __name__ == "__main__":
    unittest.main()
