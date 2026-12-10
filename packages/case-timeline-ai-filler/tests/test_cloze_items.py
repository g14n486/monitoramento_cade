import tempfile
import unittest
from pathlib import Path

from cade_case_store.case_repository import CaseRepository
from cade_case_store.database import initialize_schema, open_database
from cade_case_store.models import DiscoveredCase
from case_timeline_ai_filler.answers.answer_import import evaluate_answers
from case_timeline_ai_filler.answers.answer_validation import NO_ANSWER, REJECTED, VALID
from case_timeline_ai_filler.answers.producer import Producer
from case_timeline_ai_filler.cloze.blanks import NOT_STATED
from case_timeline_ai_filler.cloze.item_variables import CNAE_OWNER_VARIABLE, CONSULTANCY_ROLE_VARIABLE, LAW_FIRM_SIGNATURE_VARIABLE
from case_timeline_ai_filler.packs.pack_builder import build_packs
from case_timeline_ai_filler.storage.proposal_storage import list_proposals, promote, save_verdict
from case_timeline_ai_filler.storage.proposal_tables import ensure_ai_tables
from case_timeline_builder.domain.dictionaries import KIND_LAW_FIRM, Dictionaries, Entity
from case_timeline_builder.extraction.document_text import OK, DocumentText
from case_timeline_builder.storage.entry_storage import start_build
from case_timeline_builder.storage.timeline_tables import ensure_timeline_tables

NUMBER, FORMATTED = "08700000001202600", "08700.000001/2026-00"
PAGES = ("Formulário de notificação. Requerentes: Empresa A S.A. e Empresa B Ltda.",
         "Empresa A S.A. tem como atividade principal o código 47.11-3-02, comércio varejista. O mercado relevante é o de varejo.",
         "O estudo econômico anexo foi elaborado pela LCA Consultores a pedido da Empresa A S.A.\n\n"
         "Pela Empresa B Ltda., assina Fulano de Tal, OAB/SP n.º 221.632, do escritório Magalhães e Dias Advocacia.")
CNAE_KEY = "observacao:cnae:protocol:1000:2:4711-3/02:"
OAB_KEY = "observacao:oab:protocol:1000:3:SP-221632:"
DICTIONARIES = Dictionaries(entities=(Entity("Magalhães e Dias Advocacia", KIND_LAW_FIRM),))


class ItemQuestionTestCase(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.connection = open_database(Path(directory.name) / "cade.sqlite3")
        self.addCleanup(self.connection.close)
        initialize_schema(self.connection)
        ensure_timeline_tables(self.connection)
        ensure_ai_tables(self.connection)
        CaseRepository(self.connection).upsert_discovered_cases([DiscoveredCase(NUMBER, FORMATTED, "")])
        case_id = self.connection.execute("SELECT case_id FROM cases").fetchone()[0]
        self.connection.execute("INSERT INTO case_protocols (case_id, position, protocol_number, sei_document_id, document_type, document_date, access_status,"
                                " current_file_sha256, current_file_path, first_seen_at) VALUES (?, 0, '1000', '1000', 'Formulário', '2026-05-01', 'public', 'sha-1',"
                                " 'formulario.pdf', 'now')", (case_id,))
        self.connection.execute("INSERT INTO case_timeline_documents (case_id, source_ref, sei_document_id, document_kind, title, document_date, text_status, pages,"
                                " author_role) VALUES (?, 'protocol:1000', '1000', 'formulario', 'Formulário', '2026-05-01', 'ok', 3, 'externo')", (case_id,))
        for party in ("Empresa A S.A.", "Empresa B Ltda."):
            self.connection.execute("INSERT INTO case_timeline_parties (case_id, name, origin, role, role_basis) VALUES (?, ?, 'interessado', '', '')", (case_id, party))
        for kind, value, page, matched, key in (("cnae", "4711-3/02", 2, "47.11-3-02", CNAE_KEY), ("oab", "SP-221632", 3, "OAB/SP n.º 221.632", OAB_KEY)):
            self.connection.execute(
                "INSERT INTO case_timeline_observations (case_id, kind, value, document_ref, page, subject_party, subject_basis, candidates_scope, matched_text,"
                " context, extractor_id, extractor_status, observation_key) VALUES (?, ?, ?, 'protocol:1000', ?, NULL, 'nenhuma', 'documento', ?, '', 'x', 'observed', ?)",
                (case_id, kind, value, page, matched, key))
        self.connection.execute("INSERT INTO case_timeline_entities (name, kind, aliases, domains, people) VALUES ('LCA Consultores', 'consultoria_economica', 'LCA', '', '')")
        self.connection.execute(
            "INSERT INTO case_timeline_participations (case_id, entity_name, person_name, person_oab, relation, role, party_name, party_basis, matched_by, matched_text,"
            " evidence_strength, document_ref, movement_ref, page, effective_date, referenced_process, applies_to_case, context)"
            " VALUES (?, 'LCA Consultores', '', '', 'mencao', 'mencionado', 'Empresa A S.A.', 'mesmo_documento', 'nome', 'LCA Consultores', 'direto',"
            " 'protocol:1000', NULL, 3, '2026-05-01', '', 1, '')", (case_id,))
        start_build(self.connection, "b1", "logic-1", "1")
        self.connection.execute("UPDATE case_timeline_builds SET finished_at = 'now' WHERE build_id = 'b1'")
        self.connection.commit()

    def packs(self, variable: str):
        return build_packs(self.connection, DICTIONARIES, lambda protocol: DocumentText(OK, PAGES), normalized_number=NUMBER, variable=variable).packs

    def judge(self, variable: str, answer: dict[str, str], provas=("F1",)):
        (pack,) = self.packs(variable)
        cited = [s["id"] for s in pack["trechos"] if any(word in s["texto"] for word in provas)] if provas and not provas[0].startswith("F") else list(provas)
        ((_, _, verdict),) = evaluate_answers([pack], [{"pack_id": pack["pack_id"], "answer": answer, "provas": cited}]).answered
        return pack, verdict


class CnaeOwnerTests(ItemQuestionTestCase):
    def test_an_unowned_cnae_is_asked_with_the_parties_as_options_and_the_code_in_the_segments(self) -> None:
        (pack,) = self.packs(CNAE_OWNER_VARIABLE)
        self.assertEqual(pack["document"]["source_ref"], f"protocol:1000#{CNAE_KEY}")
        self.assertEqual(pack["lacunas"]["parte"]["opcoes"], ["Empresa A S.A.", "Empresa B Ltda.", "outra_empresa", NOT_STATED])
        self.assertTrue(any("47.11-3-02" in s["texto"] for s in pack["trechos"]))

    def test_the_party_and_role_become_the_owner_row(self) -> None:
        _, verdict = self.judge(CNAE_OWNER_VARIABLE, {"parte": "Empresa A S.A.", "papel": "principal"}, provas=("47.11",))
        self.assertEqual((verdict.status, verdict.answer), (VALID, {"cnae": "4711-3/02", "parte": "Empresa A S.A.", "papel": "principal"}))

    def test_a_code_quoted_as_the_relevant_market_has_no_owner(self) -> None:
        _, verdict = self.judge(CNAE_OWNER_VARIABLE, {"parte": "Empresa A S.A.", "papel": "mercado_relevante"}, provas=("47.11",))
        self.assertEqual(verdict.status, NO_ANSWER)

    def test_a_confirmed_answer_about_one_item_is_current_and_promoting_it_writes_no_timeline_value(self) -> None:
        pack, verdict = self.judge(CNAE_OWNER_VARIABLE, {"parte": "Empresa A S.A.", "papel": "principal"}, provas=("47.11",))
        save_verdict(self.connection, pack, verdict, Producer("claude-haiku-5-5", "claude-haiku-5-5"))
        (proposal,) = list_proposals(self.connection, variable=CNAE_OWNER_VARIABLE)
        self.assertFalse(proposal["stale"])
        promote(self.connection, NUMBER, str(pack["pack_id"]), "revisor")
        self.assertEqual(list_proposals(self.connection, variable=CNAE_OWNER_VARIABLE)[0]["status"], "promovida")
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM case_timeline_recorded_values").fetchone()[0], 0)

    def test_the_answer_goes_stale_when_the_document_changes(self) -> None:
        pack, verdict = self.judge(CNAE_OWNER_VARIABLE, {"parte": "Empresa A S.A.", "papel": "principal"}, provas=("47.11",))
        save_verdict(self.connection, pack, verdict, Producer("m", "m"))
        self.connection.execute("UPDATE case_protocols SET current_file_sha256 = 'sha-2'")
        self.assertTrue(list_proposals(self.connection, variable=CNAE_OWNER_VARIABLE)[0]["stale"])

    def test_item_questions_are_exported_only_when_named(self) -> None:
        variables = {p["variable"] for p in build_packs(self.connection, DICTIONARIES, lambda protocol: DocumentText(OK, PAGES), normalized_number=NUMBER).packs}
        self.assertFalse(variables & {CNAE_OWNER_VARIABLE, CONSULTANCY_ROLE_VARIABLE, LAW_FIRM_SIGNATURE_VARIABLE})


class ConsultancyRoleTests(ItemQuestionTestCase):
    def test_a_study_authored_for_a_party_becomes_economic_advice(self) -> None:
        _, verdict = self.judge(CONSULTANCY_ROLE_VARIABLE, {"papel": "autora_do_estudo", "parte": "Empresa A S.A."}, provas=("LCA",))
        self.assertEqual(verdict.answer, {"entidade": "LCA Consultores", "relacao": "assessoria_economica", "papel": "autora_do_estudo", "parte": "Empresa A S.A."})

    def test_a_citation_by_the_cade_cannot_name_a_client(self) -> None:
        _, verdict = self.judge(CONSULTANCY_ROLE_VARIABLE, {"papel": "citada_pelo_cade", "parte": "Empresa A S.A."}, provas=("LCA",))
        self.assertEqual(verdict.status, REJECTED)


class LawFirmSignatureTests(ItemQuestionTestCase):
    def test_the_firms_of_the_dictionary_are_the_options_and_a_lawyer_for_a_party_becomes_representation(self) -> None:
        (pack,) = self.packs(LAW_FIRM_SIGNATURE_VARIABLE)
        self.assertEqual(pack["lacunas"]["escritorio"]["opcoes"], ["Magalhães e Dias Advocacia", "outro_escritorio", NOT_STATED])
        _, verdict = self.judge(LAW_FIRM_SIGNATURE_VARIABLE, {"qualidade": "advogado_da_parte", "parte": "Empresa B Ltda.",
                                                             "escritorio": "Magalhães e Dias Advocacia"}, provas=("221.632",))
        self.assertEqual(verdict.answer, {"oab": "SP-221632", "parte": "Empresa B Ltda.", "escritorio": "Magalhães e Dias Advocacia",
                                          "relacao": "representacao", "forca": "indicio"})

    def test_evidence_without_the_oab_number_is_rejected(self) -> None:
        _, verdict = self.judge(LAW_FIRM_SIGNATURE_VARIABLE, {"qualidade": "advogado_da_parte", "parte": "Empresa B Ltda.", "escritorio": NOT_STATED},
                                provas=("estudo econômico",))
        self.assertEqual(verdict.reason, "a prova não contém o item perguntado")


if __name__ == "__main__":
    unittest.main()
