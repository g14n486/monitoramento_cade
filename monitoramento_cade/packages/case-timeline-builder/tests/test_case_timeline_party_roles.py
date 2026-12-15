import sqlite3
import unittest

from case_timeline_builder.storage.timeline_tables import TIMELINE_SCHEMA_VERSION, ensure_timeline_tables

from case_timeline_extraction_helpers import analyze

CAPTION = ("DESPACHO SG INSTAURAÇÃO PROCEDIMENTO PREPARATÓRIO Nº 53/2022 Processo nº 08700.009531/2022-04 "
           "Representantes: EBAZAR.COM.BR.LTDA. e MERCADO PAGO INSTITUIÇÃO DE PAGAMENTO LTDA. "
           "Advogados: Vinicius Marques de Carvalho, Marcela Mattiuzzo e Ana Valéria Fernandes. "
           "Representadas: Apple Inc. e Apple Computer Brasil Ltda. Instaure-se Procedimento Preparatório de Inquérito Administrativo. "
           "Em 2021 a Alelo S.A. também foi mencionada no corpo do despacho.")
PARTIES = ("EBAZAR.COM.BR. LTDA", "MERCADO PAGO INSTITUICAO DE PAGAMENTO LTDA", "Apple Inc", "APPLE COMPUTER BRASIL LTDA", "Marcela Mattiuzzo", "Alelo S.A.")
PP = "Finalístico: Procedimento Preparatório de Inquérito Administrativo para Apuração de Infrações à Ordem Econômica"


def roles_of(analysis):
    return {r.party_name: r.role for r in analysis.party_roles}


class PartyRoleFromCaptionTests(unittest.TestCase):
    def analysis(self, text=CAPTION, title="Despacho SG Instauração PP 53"):
        return analyze(((title, "2022-12-01"),), [[text]], parties=PARTIES, type_label=PP)

    def test_each_interested_party_gets_the_role_the_caption_label_gives_it(self) -> None:
        self.assertEqual(roles_of(self.analysis()), {
            "EBAZAR.COM.BR. LTDA": "denunciante", "MERCADO PAGO INSTITUICAO DE PAGAMENTO LTDA": "denunciante", "Marcela Mattiuzzo": "advogado",
            "Apple Inc": "representada", "APPLE COMPUTER BRASIL LTDA": "representada"})

    def test_a_party_named_only_in_the_body_after_the_caption_keeps_the_hypothesis(self) -> None:
        self.assertNotIn("Alelo S.A.", roles_of(self.analysis()))
        entry = next(e for e in self.analysis().entries if e.variable == "partes_interessadas" and e.value["nome"] == "Alelo S.A.")
        self.assertEqual((entry.value["papel"], entry.trigger_status), ("denunciante_ou_representada", "hipotese"))

    def test_the_party_row_says_which_document_proves_the_role(self) -> None:
        entry = next(e for e in self.analysis().entries if e.variable == "partes_interessadas" and e.value["nome"] == "Apple Inc")
        self.assertEqual((entry.value["papel"], entry.trigger_status), ("representada", "observado"))
        self.assertIn("1000", entry.value["papel_base"])

    def test_the_role_comes_with_the_page_the_date_and_the_excerpt_to_check(self) -> None:
        role = next(r for r in self.analysis().party_roles if r.party_name == "Apple Inc")
        self.assertEqual((role.page, role.effective_date, role.sei_document_id), (1, "2022-12-01", "1000"))
        self.assertIn("Representadas: Apple Inc", role.excerpt)

    def test_a_label_in_the_body_of_a_later_page_is_not_a_caption(self) -> None:
        analysis = analyze((("Despacho SG Instauração PP 53", "2022-12-01"),), [["Capa sem rótulos.", "Representadas: Apple Inc."]], parties=PARTIES, type_label=PP)
        self.assertEqual(analysis.party_roles, ())

    def test_the_latest_caption_wins_when_a_party_changes_role(self) -> None:
        first, second = "Representadas: Apple Inc. Instaure-se.", "Representantes: Apple Inc. Instaure-se."
        analysis = analyze((("Despacho SG Instauração PP 1", "2022-01-01"), ("Despacho SG Instauração IA 2", "2023-01-01")), [[first], [second]],
                           parties=PARTIES, type_label=PP)
        entry = next(e for e in analysis.entries if e.variable == "partes_interessadas" and e.value["nome"] == "Apple Inc")
        self.assertEqual(entry.value["papel"], "denunciante")
        self.assertEqual(len([r for r in analysis.party_roles if r.party_name == "Apple Inc"]), 2)

    def test_a_company_named_as_the_client_of_lawyers_keeps_its_own_role(self) -> None:
        # Real caption (Voto Embargos, AC 08700.000726/2021-08): "pela Oi" names whom the lawyers represent, not a lawyer.
        text = ("Requerentes: Alelo S.A. (\"Alelo\"). Advogados: pela Alelo, Marcela Mattiuzzo e outros; "
                "pelos Apple Inc, Fulano de Tal. Ementa: embargos.")
        self.assertEqual(roles_of(analyze((("Voto Embargos", "2022-02-17"),), [[text]], parties=PARTIES)),
                         {"Alelo S.A.": "requerente", "Marcela Mattiuzzo": "advogado"})

    def test_requerentes_in_the_caption_of_an_ac_parecer_give_the_requerente_role(self) -> None:
        text = "Parecer 366. Ementa: Ato de Concentração. REQUERENTES: Alelo S.A. e Marcela Mattiuzzo. Advogados: Fulano de Tal."
        analysis = analyze((("Parecer 366", "2019-12-03"),), [[text]], parties=PARTIES)
        self.assertEqual(roles_of(analysis)["Alelo S.A."], "requerente")


class GrantorRoleTests(unittest.TestCase):
    """A company that signs a power of attorney is a party, but the instrument does not say on which side (docs/vocabulario.md)."""

    def test_a_grantor_no_caption_names_is_to_be_classified_and_says_why(self) -> None:
        from case_timeline_builder.extraction.parties.interested_parties import grantor_role_and_basis
        role, basis = grantor_role_and_basis("Empresa Outorgante S.A.", {})
        self.assertEqual(role, "a_classificar")
        self.assertTrue(basis.startswith("hipotese: "))

    def test_a_grantor_the_caption_names_takes_the_caption_role(self) -> None:
        from case_timeline_builder.extraction.parties.interested_parties import grantor_role_and_basis
        from case_timeline_builder.extraction.parties.party_roles import PartyRole
        proven = {"Empresa A": PartyRole("Empresa A", "representada", "protocol:1", "1", "Despacho SG 1", "2026-01-01", 1, "Representadas: Empresa A")}
        self.assertEqual(grantor_role_and_basis("Empresa A", proven), ("representada", "documento: Despacho SG 1 (SEI 1), página 1"))


class MigrationTests(unittest.TestCase):
    def test_a_version_5_database_gets_the_party_roles_table_and_keeps_its_data(self) -> None:
        connection = sqlite3.connect(":memory:")
        connection.executescript("CREATE TABLE cases (case_id INTEGER PRIMARY KEY, formatted_number TEXT, normalized_number TEXT);"
                                 "CREATE TABLE case_timeline_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) STRICT;"
                                 "INSERT INTO case_timeline_meta VALUES ('schema_version', '5');")
        ensure_timeline_tables(connection)
        tables = {r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        self.assertIn("case_timeline_party_roles", tables)
        self.assertEqual(connection.execute("SELECT value FROM case_timeline_meta").fetchone()[0], str(TIMELINE_SCHEMA_VERSION))


if __name__ == "__main__":
    unittest.main()
