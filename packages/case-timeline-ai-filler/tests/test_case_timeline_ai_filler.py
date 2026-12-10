import tempfile
import unittest
from pathlib import Path

from cade_case_store.case_repository import CaseRepository
from cade_case_store.database import initialize_schema, open_database
from case_timeline_builder.domain.dictionaries import Dictionaries, SearchTopic
from cade_case_store.models import DiscoveredCase
from case_timeline_ai_filler.answer_validation import NAMES_OUTSIDE_PARTIES, NO_ANSWER, REJECTED, VALID, validate_answer
from case_timeline_ai_filler.answer_schemas import SCHEMAS_BY_VARIABLE
from case_timeline_ai_filler.context_pack import PROMPT_VERSION, PackSource, build_pack
from case_timeline_ai_filler.pack_builder import build_packs
from case_timeline_ai_filler.pack_files import read_jsonl, write_jsonl
from case_timeline_ai_filler.page_selection import select_pages
from case_timeline_ai_filler.plan import summarize_plan
from case_timeline_ai_filler.proposal_storage import list_proposals, promote, save_verdict
from case_timeline_ai_filler.proposal_tables import ensure_ai_tables
from case_timeline_builder.entries.entry_builder import build_timeline_entries
from case_timeline_builder.extraction.document_text import OK, DocumentText
from case_timeline_builder.storage.entry_storage import list_rows, replace_case_entries, start_build
from case_timeline_builder.storage.timeline_tables import TIMELINE_SCHEMA_VERSION, ensure_timeline_tables
from case_timeline_builder.testing import synthetic_case

NUMBER = "08700000001202600"
FORMATTED = "08700.000001/2026-00"
PAGE_ONE = "Despacho. Ato de Concentração nº 08700.000001/2026-00. Requerentes: Empresa Exemplo S.A."
PAGE_TWO = "Pelo exposto, esta SG entende que a presente Operação deve ser analisada sob o rito ordinário, nos termos da Lei."
PAGE_THREE = "Brasília, assinado eletronicamente."
TOPICS = Dictionaries(topics=(SearchTopic("rito_ordinario", ("rito ordinário",)),))


class PageSelectionTests(unittest.TestCase):
    def normalized(self, pages):
        from text_tools.text_matching import normalize_for_matching
        return tuple(normalize_for_matching(p) for p in pages)

    def test_the_first_and_last_pages_and_those_with_the_topic_are_kept_in_order(self) -> None:
        from case_timeline_builder.extraction.term_pattern import term_pattern
        pages = ("capa", "nada", "rito ordinário aqui", "nada", "assinatura")
        selected = select_pages(pages, self.normalized(pages), term_pattern(("rito ordinário",)))
        self.assertEqual([n for n, _ in selected.pages], [1, 3, 5])
        self.assertFalse(selected.truncated)

    def test_pages_beyond_the_budget_are_dropped_and_the_pack_says_it_was_cut(self) -> None:
        from case_timeline_builder.extraction.term_pattern import term_pattern
        pages = ("a" * 50, "rito ordinário " + "b" * 100, "rito ordinário " + "c" * 100, "z" * 50)
        selected = select_pages(pages, self.normalized(pages), term_pattern(("rito ordinário",)), budget_chars=220)
        self.assertEqual([n for n, _ in selected.pages], [1, 2, 4])
        self.assertTrue(selected.truncated)


class AnswerValidationTests(unittest.TestCase):
    PACK = {"variable": "rito", "case": {"parties": ["Empresa Exemplo S.A."]}, "pages": [{"page": 2, "text": PAGE_TWO}]}

    def answer(self, **changes):
        base = {"answer": {"rito": "ordinario"}, "quote": "deve ser analisada sob o rito ordinário", "page": 2}
        return {**base, **changes}

    def test_a_literal_quote_on_the_stated_page_with_an_allowed_value_is_valid(self) -> None:
        self.assertEqual(validate_answer(self.PACK, self.answer()).status, VALID)

    def test_the_quote_is_compared_ignoring_case_accents_and_line_breaks(self) -> None:
        verdict = validate_answer(self.PACK, self.answer(quote="DEVE SER ANALISADA\nsob o rito ORDINARIO"))
        self.assertEqual(verdict.status, VALID)

    def test_a_quote_that_is_not_in_the_page_is_rejected(self) -> None:
        verdict = validate_answer(self.PACK, self.answer(quote="a operação será analisada pelo rito sumário"))
        self.assertEqual((verdict.status, "literalmente" in verdict.reason), (REJECTED, True))

    def test_a_value_outside_the_closed_list_is_rejected(self) -> None:
        self.assertEqual(validate_answer(self.PACK, self.answer(answer={"rito": "rapido"})).status, REJECTED)

    def test_an_extra_field_such_as_a_date_is_rejected(self) -> None:
        self.assertEqual(validate_answer(self.PACK, self.answer(answer={"rito": "ordinario", "data": "2026-01-01"})).status, REJECTED)

    def test_a_page_that_is_not_in_the_pack_is_rejected(self) -> None:
        self.assertEqual(validate_answer(self.PACK, self.answer(page=9)).status, REJECTED)

    def test_a_quote_too_short_to_prove_anything_is_rejected(self) -> None:
        self.assertEqual(validate_answer(self.PACK, self.answer(quote="rito")).status, REJECTED)

    def test_saying_the_document_does_not_state_it_is_a_legitimate_outcome(self) -> None:
        verdict = validate_answer(self.PACK, {"answer": None, "reason": "apenas cita o despacho anterior"})
        self.assertEqual((verdict.status, verdict.reason), (NO_ANSWER, "apenas cita o despacho anterior"))

    def test_party_names_must_be_parties_the_case_already_has(self) -> None:
        pack = {"variable": "representadas", "case": {"parties": ["Empresa Exemplo S.A."]}, "pages": [{"page": 1, "text": PAGE_ONE}]}
        ok = {"answer": {"representadas": ["EMPRESA EXEMPLO S.A."]}, "quote": "Requerentes: Empresa Exemplo S.A.", "page": 1}
        self.assertEqual(validate_answer(pack, ok).status, VALID)

    def test_a_name_the_case_does_not_have_yet_is_kept_for_a_person_to_check_not_rejected(self) -> None:
        pack = {"variable": "representadas", "case": {"parties": ["Empresa Exemplo S.A."]}, "pages": [{"page": 1, "text": PAGE_ONE}]}
        later = {"answer": {"representadas": ["Outra Empresa Ltda."]}, "quote": "Requerentes: Empresa Exemplo S.A.", "page": 1}
        verdict = validate_answer(pack, later)
        self.assertEqual((verdict.status, "Outra Empresa Ltda." in verdict.reason), (NAMES_OUTSIDE_PARTIES, True))
        self.assertEqual(validate_answer(pack, {**later, "quote": "inventado que não está na página"}).status, REJECTED)


class FilesTests(unittest.TestCase):
    def test_a_bad_line_is_reported_by_its_number(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "a.jsonl"
            path.write_text('{"a": 1}\n\n{quebrado\n', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "linha 3"):
                read_jsonl(path)

    def test_records_survive_a_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "a.jsonl"
            self.assertEqual(write_jsonl(path, [{"nome": "José"}]), 1)
            self.assertEqual(read_jsonl(path), [{"nome": "José"}])


class AiFillerDatabaseTestCase(unittest.TestCase):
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
        self.add_document(0, "Despacho SG 7", "sha-1", "documento.pdf")
        self.add_document(1, "Despacho SG 8", "sha-2", "")
        start_build(self.connection, "b1", "logic-1", "1")
        self.connection.execute("UPDATE case_timeline_builds SET finished_at = 'now' WHERE build_id = 'b1'")
        self.connection.execute("INSERT INTO case_timeline_parties (case_id, name, origin, role, role_basis) VALUES (?, 'Empresa Exemplo S.A.', 'interessado', 'requerente', 'x')",
                                (self.case_id,))
        titles = (("Despacho SG 7", "2026-05-01"), ("Despacho SG 8", "2026-05-02"))
        replace_case_entries(self.connection, "b1", self.case_id, build_timeline_entries(synthetic_case(titles=titles)).entries)

    def add_document(self, position: int, title: str, sha: str, path: str) -> None:
        self.connection.execute(
            "INSERT INTO case_protocols (case_id, position, protocol_number, sei_document_id, document_type, document_date, access_status, current_file_sha256,"
            " current_file_path, first_seen_at) VALUES (?, ?, ?, ?, ?, '2026-05-01', 'public', ?, ?, 'now')",
            (self.case_id, position, str(1000 + position), str(1000 + position), title, sha, path))

    def reader(self, pages=(PAGE_ONE, PAGE_TWO, PAGE_THREE)):
        return lambda protocol: DocumentText(OK, pages)

    def packs(self, **options):
        return build_packs(self.connection, TOPICS, self.reader(), normalized_number=NUMBER, variable="rito", **options)

    def valid_pack_and_answer(self):
        (pack,) = self.packs().packs
        return pack, {"pack_id": pack["pack_id"], "answer": {"rito": "ordinario"}, "quote": "deve ser analisada sob o rito ordinário", "page": 2}


class PackBuildingTests(AiFillerDatabaseTestCase):
    def test_one_pack_per_downloaded_document_and_the_others_say_why_they_have_none(self) -> None:
        batch = self.packs()
        self.assertEqual([p["document"]["sei_document_id"] for p in batch.packs], ["1000"])
        self.assertEqual([(s.source_ref, s.reason) for s in batch.skipped], [("protocol:1001", "sem_arquivo_baixado")])

    def test_the_pack_carries_the_pages_that_matter_and_the_state_at_the_document_date(self) -> None:
        (pack,) = self.packs().packs
        self.assertEqual([p["page"] for p in pack["pages"]], [1, 2, 3])
        self.assertEqual((pack["document"]["date"], pack["prompt_version"]), ("2026-05-01", PROMPT_VERSION))
        self.assertNotIn("parties", pack["case"])  # the rite question names no party, so the list would only repeat in every pack
        self.assertEqual(sorted(pack["case"]["state_at_document_date"]), ["classe", "complexidade", "fase", "rito", "ultimo_ato"])

    def test_a_question_that_asks_for_party_names_still_carries_the_party_list(self) -> None:
        def pack_for(variable: str) -> dict:
            source = PackSource(SCHEMAS_BY_VARIABLE[variable], "08700.000001/2026-00", "1", "Despacho", "despacho_sg", "2026-05-01", "x", "protocol:1", ("Texto.",),
                                ("Empresa Exemplo S.A.",), {}, "hash", None)
            return build_pack(source)
        self.assertEqual(pack_for("representadas")["case"]["parties"], ["Empresa Exemplo S.A."])
        self.assertNotIn("parties", pack_for("rito")["case"])

    def test_a_document_where_a_text_rule_already_found_the_fact_needs_no_pack(self) -> None:
        self.connection.execute("INSERT INTO case_timeline_documents (case_id, source_ref, sei_document_id, document_kind, title, document_date, text_status, pages)"
                                " VALUES (?, 'protocol:1000', '1000', 'despacho_sg', 'Despacho SG 7', '2026-05-01', 'ok', 3)", (self.case_id,))
        self.connection.execute("INSERT INTO case_timeline_events (case_id, event_type, occurred_on, date_basis, attribute, from_value, to_value, source_kind,"
                                " document_ref, page, excerpt, trigger_id, trigger_status, evidence_strength) VALUES (?, 'rito_adotado', '2026-05-01', 'documento',"
                                " 'rito', '', 'ordinario', 'texto_do_documento', 'protocol:1000', 2, 'x', 'rito_adotado.frase', 'observed', 'direto')", (self.case_id,))
        batch = self.packs()
        self.assertEqual(batch.packs, ())
        self.assertEqual({s.reason for s in batch.skipped}, {"ja_lido_por_regra", "sem_arquivo_baixado"})

    def test_the_state_shown_leaves_out_what_the_asked_document_itself_established(self) -> None:
        self.connection.execute("INSERT INTO case_timeline_documents (case_id, source_ref, sei_document_id, document_kind, title, document_date, text_status, pages)"
                                " VALUES (?, 'protocol:1000', '1000', 'despacho_sg', 'Despacho SG 7', '2026-05-01', 'ok', 3)", (self.case_id,))
        self.connection.execute("INSERT INTO case_timeline_events (case_id, event_type, occurred_on, date_basis, attribute, from_value, to_value, source_kind,"
                                " document_ref, page, excerpt, trigger_id, trigger_status, evidence_strength) VALUES (?, 'rito_pedido', '2026-05-01', 'documento',"
                                " 'rito', '', 'ordinario', 'texto_do_documento', 'protocol:1000', 2, 'x', 'rito_pedido.frase', 'observed', 'direto')", (self.case_id,))
        (pack,) = self.packs().packs
        self.assertIsNone(pack["case"]["state_at_document_date"]["rito"])

    def test_the_pack_id_changes_when_the_document_changes(self) -> None:
        (before,) = self.packs().packs
        self.connection.execute("UPDATE case_protocols SET current_file_sha256 = 'sha-novo' WHERE protocol_number = '1000'")
        (after,) = self.packs().packs
        self.assertNotEqual(before["pack_id"], after["pack_id"])

    def test_an_unreadable_document_is_skipped_with_its_reason(self) -> None:
        batch = build_packs(self.connection, TOPICS, lambda protocol: DocumentText("no_text_layer"), normalized_number=NUMBER, variable="rito")
        self.assertIn("texto_nao_lido:no_text_layer", {s.reason for s in batch.skipped})

    def test_the_plan_counts_packs_characters_and_reasons_per_variable(self) -> None:
        (line,) = summarize_plan(self.packs())
        self.assertEqual((line["variavel"], line["pacotes"], line["linhas_sem_pacote"], line["motivos"]), ("rito", 1, 1, {"sem_arquivo_baixado": 1}))
        self.assertEqual(line["tokens_estimados"], line["caracteres"] // 4)

    def test_an_unknown_variable_is_refused_listing_the_available_ones(self) -> None:
        with self.assertRaisesRegex(ValueError, "rito"):
            build_packs(self.connection, TOPICS, self.reader(), variable="inexistente")


class ProposalLifecycleTests(AiFillerDatabaseTestCase):
    def import_valid(self):
        pack, answer = self.valid_pack_and_answer()
        save_verdict(self.connection, pack, validate_answer(pack, answer), "modelo-x")
        return pack

    def test_a_valid_proposal_is_listed_with_its_quote_and_who_answered(self) -> None:
        pack = self.import_valid()
        (proposal,) = list_proposals(self.connection, normalized_number=NUMBER)
        self.assertEqual((proposal["status"], proposal["answer"], proposal["model"], proposal["quote_page"], proposal["stale"]),
                         (VALID, {"rito": "ordinario"}, "modelo-x", 2, False))
        self.assertEqual(proposal["pack_id"], pack["pack_id"])

    def test_promoting_records_the_value_in_the_builders_table_naming_who_confirmed_it(self) -> None:
        pack = self.import_valid()
        promote(self.connection, NUMBER, pack["pack_id"], "revisora.exemplo")
        (row,) = [r for r in list_rows(self.connection, normalized_number=NUMBER, variable="rito") if r["source_ref"] == "protocol:1000"]
        self.assertEqual((row["status"], row["value"]), ("filled", {"rito": "ordinario"}))
        self.assertIn("revisora.exemplo", row["filled_by"])
        self.assertIn("modelo-x", row["filled_by"])
        self.assertEqual(list_proposals(self.connection)[0]["status"], "promovida")

    def test_a_rejected_proposal_cannot_be_promoted(self) -> None:
        pack, answer = self.valid_pack_and_answer()
        save_verdict(self.connection, pack, validate_answer(pack, {**answer, "quote": "texto inventado que não consta do documento"}), "modelo-x")
        with self.assertRaisesRegex(ValueError, "válidas"):
            promote(self.connection, NUMBER, pack["pack_id"], "revisora.exemplo")

    def test_promoting_needs_a_named_reviewer(self) -> None:
        pack = self.import_valid()
        with self.assertRaisesRegex(ValueError, "quem confirmou"):
            promote(self.connection, NUMBER, pack["pack_id"], "  ")

    def test_a_proposal_is_stale_and_not_promotable_once_the_document_changed(self) -> None:
        pack = self.import_valid()
        self.connection.execute("UPDATE case_protocols SET current_file_sha256 = 'sha-novo' WHERE protocol_number = '1000'")
        self.assertTrue(list_proposals(self.connection)[0]["stale"])
        with self.assertRaisesRegex(ValueError, "mudou"):
            promote(self.connection, NUMBER, pack["pack_id"], "revisora.exemplo")

    def test_importing_again_does_not_undo_a_promotion(self) -> None:
        pack = self.import_valid()
        promote(self.connection, NUMBER, pack["pack_id"], "revisora.exemplo")
        save_verdict(self.connection, pack, validate_answer(pack, {"answer": None, "reason": "mudei de ideia"}), "modelo-y")
        self.assertEqual(list_proposals(self.connection)[0]["status"], "promovida")

    def test_the_builder_schema_version_is_not_touched_by_this_package(self) -> None:
        versions = dict(self.connection.execute("SELECT key, value FROM case_timeline_meta").fetchall())
        self.assertEqual(versions["schema_version"], str(TIMELINE_SCHEMA_VERSION))
        self.assertEqual(self.connection.execute("SELECT value FROM case_ai_meta WHERE key = 'schema_version'").fetchone()[0], "1")

    def test_rebuilding_the_builders_rows_keeps_the_proposals(self) -> None:
        self.import_valid()
        replace_case_entries(self.connection, "b1", self.case_id, ())
        self.assertEqual(len(list_proposals(self.connection)), 1)


if __name__ == "__main__":
    unittest.main()
