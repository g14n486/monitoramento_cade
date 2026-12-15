import tempfile
import unittest
from pathlib import Path

from cade_case_store.case_repository import CaseRepository
from cade_case_store.database import initialize_schema, open_database
from cade_case_store.models import DiscoveredCase
from case_timeline_ai_filler.answers.answer_validation import VALID, validate_answer
from case_timeline_ai_filler.answers.producer import Producer
from case_timeline_ai_filler.packs.pack_builder import build_packs
from case_timeline_ai_filler.storage.proposal_storage import list_proposals, promote, save_verdict
from case_timeline_ai_filler.storage.proposal_tables import ensure_ai_tables
from case_timeline_builder.domain.dictionaries import Dictionaries
from case_timeline_builder.extraction.document_text import OK, DocumentText
from case_timeline_builder.storage.entry_storage import start_build
from case_timeline_builder.storage.timeline_tables import ensure_timeline_tables

NUMBER, FORMATTED = "08700000001202600", "08700.000001/2026-00"
PAGES = ("Parecer nº 11/2026. Ato de Concentração nº 08700.000001/2026-00.",
         "EMENTA: Ato de Concentração. Rito Ordinário. Lei nº 12.529/2011. Requerentes: Empresa Exemplo S.A.",
         "Empresa Exemplo S.A. 61.10-8-01 - Serviços de telefonia fixa comutada",
         "Brasília, assinado eletronicamente.")
EVENT_KEY = "evento:text_rule.rito_adotado.ementa:protocol:1000:2:ordinario"
CNAE_KEY = "observacao:cnae:protocol:1000:3:6110-8/01:Empresa Exemplo S.A."


class CheckPackTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.connection = open_database(Path(directory.name) / "cade.sqlite3")
        self.addCleanup(self.connection.close)
        initialize_schema(self.connection)
        ensure_timeline_tables(self.connection)
        ensure_ai_tables(self.connection)
        CaseRepository(self.connection).upsert_discovered_cases([DiscoveredCase(NUMBER, FORMATTED, "")])
        self.case_id = self.connection.execute("SELECT case_id FROM cases").fetchone()[0]
        self.connection.execute("INSERT INTO case_protocols (case_id, position, protocol_number, sei_document_id, document_type, document_date, access_status,"
                                " current_file_sha256, current_file_path, first_seen_at) VALUES (?, 0, '1000', '1000', 'Parecer 11', '2026-05-01', 'public', 'sha-1',"
                                " 'parecer.pdf', 'now')", (self.case_id,))
        self.connection.execute("INSERT INTO case_timeline_documents (case_id, source_ref, sei_document_id, document_kind, title, document_date, text_status, pages,"
                                " author_role) VALUES (?, 'protocol:1000', '1000', 'parecer', 'Parecer 11', '2026-05-01', 'ok', 4, 'superintendencia_geral')",
                                (self.case_id,))
        self.connection.execute("INSERT INTO case_timeline_parties (case_id, name, origin, role, role_basis) VALUES (?, 'Empresa Exemplo S.A.', 'interessado', '', '')",
                                (self.case_id,))
        self.connection.execute(
            "INSERT INTO case_timeline_events (case_id, event_type, occurred_on, date_basis, attribute, from_value, to_value, source_kind, document_ref, page,"
            " excerpt, trigger_id, trigger_status, evidence_strength, event_key) VALUES (?, 'rito_adotado', '2026-05-01', 'documento', 'rito', '', 'ordinario',"
            " 'texto_do_documento', 'protocol:1000', 2, 'Ato de Concentração. Rito Ordinário.', 'text_rule.rito_adotado.ementa', 'observado', 'direto', ?)",
            (self.case_id, EVENT_KEY))
        self.connection.execute(
            "INSERT INTO case_timeline_observations (case_id, kind, value, document_ref, page, subject_party, subject_basis, candidates_scope, matched_text,"
            " context, extractor_id, extractor_status, observation_key) VALUES (?, 'cnae', '6110-8/01', 'protocol:1000', 3, 'Empresa Exemplo S.A.',"
            " 'mesma_linha', 'documento', '61.10-8-01', 'Empresa Exemplo S.A. 61.10-8-01', 'cnae.codigo', 'observado', ?)", (self.case_id, CNAE_KEY))
        start_build(self.connection, "b1", "logic-1", "1")
        self.connection.execute("UPDATE case_timeline_builds SET finished_at = 'now' WHERE build_id = 'b1'")
        self.connection.commit()

    def packs(self, reader=lambda protocol: DocumentText(OK, PAGES)):
        return build_packs(self.connection, Dictionaries(), reader, normalized_number=NUMBER, variable="conferencia")

    def answer(self, pack, quote, page):
        return validate_answer(pack, {"answer": {"veredito": "confirma"}, "quote": quote, "page": page})

    def test_one_pack_per_item_a_rule_read_naming_the_item_and_showing_its_page_and_the_neighbours(self) -> None:
        event_pack, cnae_pack = sorted(self.packs().packs, key=lambda p: p["conferir"]["tipo"])
        self.assertEqual((event_pack["variable"], event_pack["document"]["source_ref"], event_pack["document"]["document_ref"]),
                         ("conferencia", EVENT_KEY, "protocol:1000"))
        self.assertEqual(event_pack["conferir"]["o_que"], "rito_adotado: rito = ordinario")
        self.assertEqual([p["page"] for p in event_pack["pages"]], [1, 2, 3])
        self.assertEqual(cnae_pack["conferir"]["o_que"], "CNAE 6110-8/01 é atividade de Empresa Exemplo S.A.")
        self.assertEqual([p["page"] for p in cnae_pack["pages"]], [2, 3, 4])

    def test_the_pack_does_not_carry_the_automatic_checks_so_the_reading_is_independent(self) -> None:
        self.assertTrue(all(set(p["conferir"]) == {"tipo", "o_que", "pagina", "trecho", "regra"} for p in self.packs().packs))

    def test_a_document_without_text_is_skipped_with_the_reason(self) -> None:
        batch = self.packs(reader=lambda protocol: DocumentText("sem_camada_de_texto", ()))
        self.assertEqual((batch.packs, {s.reason for s in batch.skipped}), ((), {"texto_nao_lido:sem_camada_de_texto"}))

    def test_checking_is_asked_for_by_name_only_never_part_of_the_default_export(self) -> None:
        everything = build_packs(self.connection, Dictionaries(), lambda protocol: DocumentText(OK, PAGES), normalized_number=NUMBER).packs
        self.assertNotIn("conferencia", {p["variable"] for p in everything})

    def test_a_checked_verdict_is_stored_against_the_item_and_goes_stale_when_the_item_is_gone(self) -> None:
        pack = next(p for p in self.packs().packs if p["conferir"]["tipo"] == "evento")
        verdict = self.answer(pack, "EMENTA: Ato de Concentração. Rito Ordinário.", 2)
        self.assertEqual(verdict.status, VALID)
        save_verdict(self.connection, pack, verdict, Producer("claude-haiku-5-5"))
        (proposal,) = list_proposals(self.connection, variable="conferencia")
        self.assertEqual((proposal["source_ref"], proposal["stale"]), (EVENT_KEY, False))
        self.connection.execute("DELETE FROM case_timeline_events")
        self.assertTrue(list_proposals(self.connection, variable="conferencia")[0]["stale"])

    def test_a_verdict_goes_stale_when_the_document_changed(self) -> None:
        pack = next(p for p in self.packs().packs if p["conferir"]["tipo"] == "evento")
        save_verdict(self.connection, pack, self.answer(pack, "EMENTA: Ato de Concentração. Rito Ordinário.", 2), Producer("claude-haiku-5-5"))
        self.connection.execute("UPDATE case_protocols SET current_file_sha256 = 'sha-2'")
        self.assertTrue(list_proposals(self.connection, variable="conferencia")[0]["stale"])

    def test_confirming_a_verdict_marks_it_and_records_no_timeline_value(self) -> None:
        pack = next(p for p in self.packs().packs if p["conferir"]["tipo"] == "evento")
        save_verdict(self.connection, pack, self.answer(pack, "EMENTA: Ato de Concentração. Rito Ordinário.", 2), Producer("claude-haiku-5-5"))
        promote(self.connection, NUMBER, str(pack["pack_id"]), "revisora")
        self.assertEqual(list_proposals(self.connection, variable="conferencia")[0]["status"], "promovida")
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM case_timeline_recorded_values").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
