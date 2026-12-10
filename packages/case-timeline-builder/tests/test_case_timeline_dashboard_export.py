import sqlite3
import unittest

from case_timeline_builder.dashboard_export import export_dashboard_data
from case_timeline_builder.storage.timeline_tables import ensure_timeline_tables

SUMMARY_COLUMNS = ("case_id, case_class, case_class_basis, rite, rite_basis, class_change_count, rite_change_count, complexo, complexity_declared_on, phase, phase_since,"
                   " opened_on, closed_on, closing_basis, days_to_closing, protocol_count, movement_count, meeting_document_count, dee_involved,"
                   " economic_advisor_count, law_firm_count, interested_party_count, declared_sector_cnae, operation_nature, last_movement_at, last_movement_unit, state_as_of")


class DashboardExportTests(unittest.TestCase):
    @staticmethod
    def requerente(data, name):
        return next(r for r in data["requerentes"] if r["name"] == name)

    def setUp(self) -> None:
        self.connection = sqlite3.connect(":memory:")
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(
            "CREATE TABLE cases (case_id INTEGER PRIMARY KEY, formatted_number TEXT, normalized_number TEXT, public_url TEXT);"
            "CREATE TABLE case_interested_parties (case_id INTEGER, position INTEGER, party_name TEXT);"
            "INSERT INTO cases VALUES (1, '08700.000001/2024-01', '08700000001202401', 'https://x/1'), (2, '08700.000002/2025-02', '08700000002202502', 'https://x/2');"
            "INSERT INTO case_interested_parties VALUES (1, 0, 'Empresa A S.A.'), (1, 1, 'Empresa B S.A.'), (2, 0, 'Empresa C Ltda.');")
        ensure_timeline_tables(self.connection)
        self.connection.executescript(
            "INSERT INTO case_timeline_entities (name, kind, aliases, domains, people) VALUES ('Banca Exemplo', 'escritorio_de_direito', '', '', ''),"
            " ('Consultoria Exemplo', 'consultoria_economica', '', '', '');"
            f"INSERT INTO case_timeline_case_summary ({SUMMARY_COLUMNS}) VALUES"
            " (1, 'AC', 'perfil_do_tipo_cadastral', 'ordinario', 'rito_adotado', 0, 0, 1, '2024-03-01', 'encerrada', '2024-09-01', '2024-01-10', '2024-09-01',"
            "  'transito_em_julgado', 235, 40, 90, 1, 1, 1, 1, 2, '4711-3/02', 'aquisição de controle', '2024-09-01T10:00:00', 'SG', '2026-12-09'),"
            " (2, 'AC', 'perfil_do_tipo_cadastral', 'sumario', 'rito_adotado', 0, 0, NULL, NULL, NULL, NULL, '2025-02-03', NULL, NULL, NULL, 10, 20, 0, 0, 0, 0, 1,"
            "  NULL, NULL, NULL, NULL, '2026-12-09');")
        self.connection.executescript(
            "INSERT INTO case_timeline_parties (case_id, name, origin, role, role_basis) VALUES (1, 'Empresa A S.A.', 'interessado', 'requerente', 'x'),"
            " (2, 'Empresa C Ltda.', 'interessado', 'requerente', 'x');"
            "INSERT INTO case_timeline_documents (case_id, source_ref, sei_document_id, document_kind, title, document_date, text_status, pages) VALUES"
            " (1, 'protocol:1', '1', 'peticao', 'Petição', '2024-01-20', 'ok', 1);")
        for relation, entity in (("representacao", "Banca Exemplo"), ("assessoria_economica", "Consultoria Exemplo")):
            self.connection.execute(
                "INSERT INTO case_timeline_participations (case_id, entity_name, person_name, person_oab, relation, role, party_name, party_basis, matched_by,"
                " matched_text, evidence_strength, document_ref, page, effective_date, referenced_process, applies_to_case, context)"
                " VALUES (1, ?, 'p', '', ?, 'outorgado', 'Empresa A S.A.', 'titulo', 'x', 'x', 'direto', 'protocol:1', 1, '2024-01-20', '', 1, '')", (entity, relation))
        self.connection.executescript(
            "INSERT INTO case_timeline_cnae_sections (section, name, division_from, division_to) VALUES ('G', 'Comércio', 45, 47);"
            "INSERT INTO case_timeline_legal_deadlines (key, days, legal_basis) VALUES ('ordinario', 240, 'Lei 12.529/2011, art. 88, § 2º');")
        self.data = export_dashboard_data(self.connection)

    def test_a_case_row_has_the_fields_the_base_table_of_the_dashboard_shows(self) -> None:
        case = next(c for c in self.data["cases"] if c["processo"] == "08700.000001/2024-01")
        self.assertEqual((case["tipo"], case["autuacao"], case["year"], case["status"], case["duracaoDias"]), ("AC Ordinário", "10/01/2024", 2024, "Encerrado", 235))
        self.assertEqual((case["partes"], case["escritorio"], case["consultoria"], case["complexo"], case["dee"], case["hasMeeting"]),
                         ("Empresa A S.A. × Empresa B S.A.", "Banca Exemplo", "Consultoria Exemplo", True, True, True))

    def test_what_is_not_known_is_null_and_not_a_made_up_value(self) -> None:
        case = next(c for c in self.data["cases"] if c["processo"] == "08700.000002/2025-02")
        self.assertEqual((case["complexo"], case["duracaoDias"], case["status"], case["setor"], case["prazoLegal"], case["tempestividade"]), (None, None, None, None, None, None))
        self.assertEqual((case["escritorio"], case["consultoria"], case["hasMeeting"]), ("", "", False))

    def test_a_consultancy_carries_its_cases_and_its_share_of_the_cases_with_economic_advice(self) -> None:
        (consultancy,) = self.data["consultancies"]
        self.assertEqual((consultancy["name"], consultancy["cases"], consultancy["share"]), ("Consultoria Exemplo", 1, 100.0))
        self.assertEqual(consultancy["entry"], 10)

    def test_a_mention_of_a_consultancy_is_not_an_engagement_and_never_pushes_the_share_past_100(self) -> None:
        self.connection.execute(
            "INSERT INTO case_timeline_participations (case_id, entity_name, person_name, person_oab, relation, role, party_name, party_basis, matched_by,"
            " matched_text, evidence_strength, document_ref, page, effective_date, referenced_process, applies_to_case, context)"
            " VALUES (2, 'Consultoria Exemplo', 'p', '', 'mencao', 'citado', NULL, 'x', 'x', 'x', 'indicio', 'protocol:1', 1, '2025-02-04', '', 1, '')")
        (consultancy,) = export_dashboard_data(self.connection)["consultancies"]
        self.assertEqual((consultancy["cases"], consultancy["share"]), (1, 100.0))

    def test_the_partnership_counts_a_firm_and_an_advisor_only_for_the_same_party_in_the_same_case(self) -> None:
        (firm,) = self.data["firms"]
        self.assertEqual((firm["firm"], firm["portfolio"], firm["withEcon"], firm["values"]), ("Banca Exemplo", 1, 1, {"Consultoria Exemplo": 1}))

    def test_requerentes_are_split_by_rite_and_list_their_firms(self) -> None:
        requerente = self.requerente(self.data, "Empresa A S.A.")
        self.assertEqual((requerente["name"], requerente["total"], requerente["ordinario"], requerente["sumario"], requerente["firms"]), ("Empresa A S.A.", 1, 1, 0, {"Banca Exemplo": 1}))

    def test_a_requerente_without_an_identified_firm_is_still_counted(self) -> None:
        requerente = self.requerente(self.data, "Empresa C Ltda.")
        self.assertEqual((requerente["total"], requerente["sumario"], requerente["firms"]), (1, 1, {}))

    def test_two_names_with_the_same_cnpj_root_are_one_requerente_across_cases(self) -> None:
        self.connection.executescript(
            "INSERT INTO case_timeline_party_companies (case_id, party_name, cnpj_root) VALUES (1, 'Empresa A S.A.', '11222333'), (2, 'Empresa C Ltda.', '11222333');")
        self.connection.execute(
            "INSERT INTO case_timeline_participations (case_id, entity_name, person_name, person_oab, relation, role, party_name, party_basis, matched_by,"
            " matched_text, evidence_strength, document_ref, page, effective_date, referenced_process, applies_to_case, context)"
            " VALUES (2, 'Banca Exemplo', 'p', '', 'representacao', 'outorgado', 'Empresa C Ltda.', 'titulo', 'x', 'x', 'direto', 'protocol:1', 1, '2025-02-05', '', 1, '')")
        self.connection.execute("INSERT INTO case_timeline_documents (case_id, source_ref, sei_document_id, document_kind, title, document_date, text_status, pages)"
                                " VALUES (2, 'protocol:1', '2', 'peticao', 'Petição', '2025-02-05', 'ok', 1)")
        requerente = self.requerente(export_dashboard_data(self.connection), "Empresa A S.A.")
        self.assertEqual((requerente["total"], requerente["ordinario"], requerente["sumario"]), (2, 1, 1))

    def test_a_case_with_many_participations_of_the_same_firm_counts_once_per_rite(self) -> None:
        for page in (2, 3, 4):
            self.connection.execute(
                "INSERT INTO case_timeline_participations (case_id, entity_name, person_name, person_oab, relation, role, party_name, party_basis, matched_by,"
                " matched_text, evidence_strength, document_ref, page, effective_date, referenced_process, applies_to_case, context)"
                " VALUES (1, 'Banca Exemplo', 'p', '', 'representacao', 'outorgado', 'Empresa A S.A.', 'titulo', 'x', 'x', 'direto', 'protocol:1', ?, '2024-01-21', '', 1, '')",
                (page,))
        requerente = self.requerente(export_dashboard_data(self.connection), "Empresa A S.A.")
        self.assertEqual((requerente["total"], requerente["ordinario"], requerente["firms"]), (1, 1, {"Banca Exemplo": 1}))

    def test_a_requerente_with_two_firms_in_one_case_is_one_case_not_two(self) -> None:
        self.connection.execute("INSERT INTO case_timeline_entities (name, kind, aliases, domains, people) VALUES ('Outra Banca', 'escritorio_de_direito', '', '', '')")
        self.connection.execute(
            "INSERT INTO case_timeline_participations (case_id, entity_name, person_name, person_oab, relation, role, party_name, party_basis, matched_by,"
            " matched_text, evidence_strength, document_ref, page, effective_date, referenced_process, applies_to_case, context)"
            " VALUES (1, 'Outra Banca', 'q', '', 'representacao', 'outorgado', 'Empresa A S.A.', 'titulo', 'x', 'x', 'direto', 'protocol:1', 1, '2024-01-22', '', 1, '')")
        requerente = self.requerente(export_dashboard_data(self.connection), "Empresa A S.A.")
        self.assertEqual((requerente["total"], requerente["ordinario"], requerente["firms"]), (1, 1, {"Banca Exemplo": 1, "Outra Banca": 1}))

    def test_the_sector_comes_from_the_declared_cnae_and_the_legal_deadline_from_the_reference_table(self) -> None:
        case = next(c for c in self.data["cases"] if c["processo"] == "08700.000001/2024-01")
        self.assertEqual((case["setor"], case["prazoLegal"], case["natureza"]), ("Comércio", 240, "aquisição de controle"))

    def test_a_block_is_a_gap_only_while_its_source_is_empty(self) -> None:
        self.assertEqual(self.data["gaps"], ["tempestividade", "fatores_de_alongamento", "resultado_da_decisao"])

    def test_without_reference_rows_or_declared_sectors_those_blocks_become_gaps(self) -> None:
        self.connection.execute("DELETE FROM case_timeline_legal_deadlines")
        self.connection.execute("UPDATE case_timeline_case_summary SET declared_sector_cnae = NULL, operation_nature = NULL")
        gaps = export_dashboard_data(self.connection)["gaps"]
        self.assertTrue({"setores", "prazos_legais", "natureza_da_operacao"} <= set(gaps))


if __name__ == "__main__":
    unittest.main()
