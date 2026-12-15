import sqlite3
import unittest

from case_timeline_builder.domain.dictionaries import KIND_ECONOMIC_CONSULTANCY, KIND_LAW_FIRM, Dictionaries, Entity
from case_timeline_builder.storage.extraction_storage import list_participations, replace_case_results, write_entities
from case_timeline_builder.extraction.third_parties.mention_roles import AUTHOR, CITED, MENTIONED, role_of_mention
from case_timeline_builder.storage.timeline_tables import ensure_timeline_tables
from case_timeline_extraction_helpers import FFU, SPORTS, TEST_EXTRACTOR, analyze

MAGALHAES = Entity("Magalhães e Dias Advocacia", KIND_LAW_FIRM, ("Magalhães Dias",), ("magalhaesdias.com.br",), ("Gabriel Nogueira Dias",))
PONTUAL = Entity("Eduardo Pontual Ribeiro", KIND_ECONOMIC_CONSULTANCY, ("Eduardo Pontual",), (), ("Eduardo Pontual Ribeiro",))
DICTIONARIES = Dictionaries(entities=(MAGALHAES, PONTUAL))

POWER_OF_ATTORNEY = ("PROCURAÇÃO OUTORGANTE: Futebol Forte União, pessoa jurídica, por seu representante, nomeia seus procuradores "
                     "Gabriel Nogueira Dias, inscrito na OAB/SP sob nº 221.632, e Ana Souza Lima, OAB/SP 123.456, todos do escritório "
                     "Magalhães e Dias Advocacia, para o foro em geral.")
SUBSTITUTION = ("SUBSTABELECIMENTO. Substabeleço, na pessoa dos advogados Gabriel Nogueira Dias, OAB/SP 221.632, os poderes que me foram "
                "conferidos por Fortaleza EC Sociedade Anônima, Cuiabá Esporte Clube Sociedade Anônima, nos autos do Processo "
                "Administrativo nº 08700.005511/2023-37.")


class MentionRoleTests(unittest.TestCase):
    def role(self, text: str, name: str) -> str:
        return role_of_mention(text.lower(), text.lower().index(name.lower()))

    def test_an_opinion_written_by_someone_has_that_someone_as_author(self) -> None:
        self.assertEqual(self.role("Parecer econômico elaborado pelo Professor Eduardo Pontual Ribeiro", "Eduardo"), AUTHOR)

    def test_a_past_decision_quoted_by_the_filing_makes_a_citation(self) -> None:
        self.assertEqual(self.role("como assentou o Conselheiro Eduardo Pontual Ribeiro no voto", "Eduardo"), CITED)

    def test_a_plain_mention_stays_a_mention(self) -> None:
        self.assertEqual(self.role("Reunião com Eduardo Pontual Ribeiro na sede", "Eduardo"), MENTIONED)


class RepresentationTests(unittest.TestCase):
    def rows(self, title: str, text: str):
        analysis = analyze(((title, "2026-04-30"),), [[text]], dictionaries=DICTIONARIES)
        return [p for p in analysis.participations if p.relation == "representacao"], analysis

    def test_a_power_of_attorney_ties_each_lawyer_to_the_party_who_granted_it(self) -> None:
        rows, _ = self.rows("Procuração", POWER_OF_ATTORNEY)
        self.assertEqual({(p.person_name, p.person_oab, p.party_name, p.entity_name) for p in rows},
                         {("Gabriel Nogueira Dias", "SP-221632", FFU, MAGALHAES.name), ("Ana Souza Lima", "SP-123456", FFU, MAGALHAES.name)})
        self.assertTrue(all(p.sei_document_id == "1000" and p.party_basis == "outorgante" and p.applies_to_case for p in rows))

    def test_the_opening_formula_of_a_power_of_attorney_is_not_the_grantor(self) -> None:
        # Real openings (AC 08700.000726/2021-08), including the OCR misreading "Feio" for "Pelo".
        lawyer = " nomeia seu procurador Gabriel Nogueira Dias, OAB/SP 221.632."
        for opening in ("PROCURAÇÃO Pelo presente instrumento particular de mandato, Claro S.A., sociedade",
                        "PROCURAÇÃO Feio presente instrumento particular, Claro S.A. ('Claro'), sociedade",
                        "POWER OF ATTORNEY PROCURAÇÃO By means of the present Power of Attorney, Claro S.A., a company",
                        "PROCURAÇÃO CLARO Pelo presente instrumento particular de mandato, Claro S.A., sociedade",
                        "PROCURAÇÃO Por este instrumento particular, Claro S.A., sociedade",
                        # Two-column bilingual instrument (PA 08700.009531/2022-04): the columns interleave.
                        "POWER OF ATTORNEY PROCURAÇÃO By means of the present Power of Attorney, CLARO Pelo presente instrumento "
                        "particular de mandato, Claro S.A., a company incorporated"):
            with self.subTest(opening=opening):
                rows, _ = self.rows("Procuração", opening + lawyer)
                self.assertEqual({p.party_name for p in rows}, {"Claro S.A"})

    def test_attachment_names_in_a_cover_email_are_not_a_grantor(self) -> None:
        email = ("Assunto: Juntada de Procuração Boa tarde, segue a Procuração. Anexos: Procuração iFood.PDF; Substabelecimento - iFood.pdf Prezados, "
                 "requeremos a juntada. Gabriel Nogueira Dias, OAB/SP 221.632.")
        rows, _ = self.rows("Procuração", email)
        self.assertEqual(rows, [])

    def test_a_later_heading_names_the_grantor_when_the_first_one_is_a_file_label(self) -> None:
        text = ("Anexo I Procuração 23 GED LS - 225276 PROCURAÇÃO SERCOMTEL TELECOMUNICAÇÕES S.A. (\"Sercomtel\"), sociedade anônima, "
                "nomeia Gabriel Nogueira Dias, OAB/SP 221.632.")
        rows, _ = self.rows("Procuração", text)
        self.assertEqual({p.party_name for p in rows}, {"SERCOMTEL TELECOMUNICAÇÕES S.A"})

    def test_a_substitution_for_another_process_is_kept_but_marked_as_not_applying(self) -> None:
        rows, analysis = self.rows("Substabelecimento", SUBSTITUTION)
        self.assertEqual({p.party_name for p in rows}, {"Fortaleza EC Sociedade Anônima", "Cuiabá Esporte Clube Sociedade Anônima"})
        self.assertTrue(all(p.referenced_process == "08700.005511/2023-37" and not p.applies_to_case for p in rows))
        self.assertIn("Fortaleza EC Sociedade Anônima", {party.name for party in analysis.parties})

    def test_a_cnpj_written_next_to_a_grantor_is_tied_to_that_grantor(self) -> None:
        petition = "Cuiabá Esporte Clube Sociedade Anônima, inscrita no CNPJ sob o nº 11.222.333/0001-81, requer a juntada."
        analysis = analyze((("Substabelecimento", "2026-04-30"), ("Petição", "2026-05-02")), [[SUBSTITUTION], [petition]], dictionaries=DICTIONARIES)
        cnpjs = {(o.value, o.subject) for o in analysis.observations if o.kind == "cnpj"}
        self.assertEqual(cnpjs, {("11.222.333/0001-81", "Cuiabá Esporte Clube Sociedade Anônima")})

    def test_a_consultancy_named_in_a_power_of_attorney_is_never_the_law_firm_of_its_lawyers(self) -> None:
        text = POWER_OF_ATTORNEY.replace("Gabriel Nogueira Dias", "João Pereira Santos").replace("Magalhães e Dias Advocacia", "Eduardo Pontual Ribeiro")
        rows, _ = self.rows("Procuração", text)
        self.assertEqual({p.entity_name for p in rows}, {None})

    def test_only_relations_that_apply_to_this_case_become_timeline_rows(self) -> None:
        _, own = self.rows("Procuração", POWER_OF_ATTORNEY)
        _, other = self.rows("Substabelecimento", SUBSTITUTION)
        filled = lambda analysis: [e for e in analysis.entries if e.variable == "advogados_e_escritorios" and e.status == "preenchido"]  # noqa: E731
        self.assertTrue(filled(own))
        self.assertFalse(filled(other))

    def test_the_author_of_an_opinion_is_economic_advice_and_a_citation_is_not(self) -> None:
        text = "Parecer elaborado pelo Professor Eduardo Pontual Ribeiro para a Futebol Forte União.\n\nComo assentou o Conselheiro Eduardo Pontual."
        analysis = analyze((("Parecer", "2026-05-01"),), [[text]], dictionaries=DICTIONARIES)
        found = {(p.relation, p.role) for p in analysis.participations if p.entity_name == PONTUAL.name}
        self.assertEqual(found, {("assessoria_economica", AUTHOR), ("mencao", CITED)})
        self.assertEqual([e.value["entidade"] for e in analysis.entries if e.variable == "consultorias_economicas" and e.status == "preenchido"],
                         [PONTUAL.name])

    def test_a_group_word_in_the_title_ties_the_filing_to_every_notifying_party(self) -> None:
        text = "Peça assinada pelo escritório Magalhães Dias."
        analysis = analyze((("Petição Requerentes", "2026-05-01"),), [[text]], dictionaries=DICTIONARIES)
        filed_for = {p.party_name for p in analysis.participations if p.relation == "representacao"}
        self.assertEqual(filed_for, {FFU, SPORTS})


class RelationalStorageTests(unittest.TestCase):
    def stored(self):
        connection = sqlite3.connect(":memory:")
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript("CREATE TABLE cases (case_id INTEGER PRIMARY KEY, formatted_number TEXT, normalized_number TEXT);"
                                 "INSERT INTO cases VALUES (1, '08700.000001/2026-00', '08700000001202600');")
        ensure_timeline_tables(connection)
        connection.execute("INSERT INTO case_timeline_builds (build_id, started_at, logic_hash, logic_version) VALUES ('b', 'now', 'h', '1')")
        analysis = analyze((("Procuração", "2026-04-30"),), [[POWER_OF_ATTORNEY]], dictionaries=DICTIONARIES)
        write_entities(connection, DICTIONARIES)
        replace_case_results(connection, "b", 1, analysis)
        return connection

    def test_rebuilding_a_case_does_not_pile_up_mentions_read_from_movements(self) -> None:
        """A mention in a movement has no document and no party: the rebuild must still replace it, not add a copy."""
        connection = self.stored()
        movement = ("Disponibilizado acesso externo para Fulano de Tal (***@magalhaesdias.com.br)", "2026-05-02T10:00:00")
        analysis = analyze((("Procuração", "2026-04-30"),), [[POWER_OF_ATTORNEY]], dictionaries=DICTIONARIES, movements=(movement,))
        for _ in range(2):
            replace_case_results(connection, "b", 1, analysis)
        from_movements = connection.execute("SELECT COUNT(*) FROM case_timeline_participations WHERE movement_ref IS NOT NULL").fetchone()[0]
        self.assertEqual(from_movements, len([p for p in analysis.participations if p.source_ref.startswith("movement:")]))
        self.assertGreater(from_movements, 0)

    def test_storing_the_same_case_twice_leaves_every_table_as_storing_it_once(self) -> None:
        connection = self.stored()
        movement = ("Disponibilizado acesso externo para Fulano de Tal (***@magalhaesdias.com.br)", "2026-05-02T10:00:00")
        analysis = analyze((("Procuração", "2026-04-30"),), [[POWER_OF_ATTORNEY]], dictionaries=DICTIONARIES, movements=(movement,))
        tables = [name for (name,) in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name LIKE 'case_timeline_%'")]

        def counts() -> dict[str, int]:
            return {table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in tables}

        replace_case_results(connection, "b", 1, analysis)
        once = counts()
        replace_case_results(connection, "b", 1, analysis)
        self.assertEqual(counts(), once)

    def test_each_stored_document_says_which_extractor_read_its_text(self) -> None:
        self.assertEqual([tuple(r) for r in self.stored().execute("SELECT sei_document_id, text_extractor FROM case_timeline_documents")],
                         [("1000", TEST_EXTRACTOR)])

    def test_every_foreign_key_resolves_after_a_build(self) -> None:
        self.assertEqual(self.stored().execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_the_representation_view_answers_who_defended_whom_with_the_document(self) -> None:
        rows = self.stored().execute("SELECT party_name, entity_name, person_oab, sei_document_id FROM v_case_timeline_representation").fetchall()
        self.assertEqual({(r[0], r[1], r[2], r[3]) for r in rows},
                         {(FFU, MAGALHAES.name, "SP-221632", "1000"), (FFU, MAGALHAES.name, "SP-123456", "1000")})

    def test_a_listing_can_be_filtered_by_relation(self) -> None:
        connection = self.stored()
        self.assertTrue(list_participations(connection, relation="representacao"))
        self.assertFalse(list_participations(connection, relation="assessoria_economica"))

    def test_rebuilding_a_case_replaces_its_rows_without_orphans(self) -> None:
        connection = self.stored()
        analysis = analyze((("Procuração", "2026-04-30"),), [[POWER_OF_ATTORNEY]], dictionaries=DICTIONARIES)
        replace_case_results(connection, "b", 1, analysis)
        count = connection.execute("SELECT COUNT(*) FROM case_timeline_participations WHERE relation = 'representacao'").fetchone()[0]
        self.assertEqual(count, 2)
        self.assertEqual(connection.execute("PRAGMA foreign_key_check").fetchall(), [])


if __name__ == "__main__":
    unittest.main()
