import json
import sqlite3
import unittest

from document_text.segments import Segment
from ai_reading.by_document.answer_check import check_reading, proof_holds
from ai_reading.by_document.anchor_scope import ANCHORS, REST, case_scope, in_stage
from ai_reading.by_document.schema import COMPLETE, METADATA, PARTIES, levels_by_kind, reading_schema, schema_version
from ai_reading.by_document.text_cleaning import clean_pages, reading_segments
from ai_reading.by_document.pack import ReadingDocument, ReadingScope, build_reading_packs, split_in_pieces
from ai_reading.by_document.vocabulary import AC, CONDUTAS, GERAL, PARTE, SG, TRIBUNAL_ORGAO, fields_for
from ai_reading.storage.reading_tables import READING_DDL
from timeline_builder.triggers import ALL_TRIGGERS


def document(pages: tuple[str, ...], kind: str = "parecer", case_class: str = "AC") -> ReadingDocument:
    return ReadingDocument("08700.000001/2026-01", case_class, ("Empresa A",), "protocol:1", "1", "Parecer 1", kind, "2026-01-01", "CGAA2",
                           "superintendencia_geral", "sha", "html v1", pages)


def answer(**lists: object) -> dict[str, object]:
    """A reading of the pack of CheckTests (segment 1: 'Trata-se de ato de concentração.', 2: 'Aprovo sem restrições.')."""
    return {"categoria": "parecer", "categoria_prova": {"trecho_id": 1, "prova": "ato de concentração"}, "descricao": "x", **lists}


def act(proof: str) -> dict[str, object]:
    return {"ato": "aprovacao_sem_restricoes_sg", "trecho_id": 2, "prova": proof, "contexto": "a SG aprovou a operação sem restrições"}


class TriageTests(unittest.TestCase):
    def test_every_kind_the_builder_classifies_has_a_reading_level(self) -> None:
        kinds = {trigger.document_kind for trigger in ALL_TRIGGERS if trigger.document_kind}
        self.assertEqual(kinds - set(levels_by_kind()), set())
        self.assertEqual(set(levels_by_kind()) - kinds, set())

    def test_emails_and_receipts_go_by_their_metadata_and_the_certificate_of_finality_is_read(self) -> None:
        levels = levels_by_kind()
        self.assertEqual((levels["email"], levels["recibo_protocolo"], levels["certidao_transito_julgado"]), (METADATA, METADATA, "atos"))
        with self.assertRaises(ValueError):
            reading_schema(AC, SG, METADATA)


class CompetencePruningTests(unittest.TestCase):
    """Plan, 5.7.1: a value the issuing body cannot produce is never offered."""

    def test_complexity_is_offered_only_to_the_sg_in_an_ac(self) -> None:
        self.assertIn("declarado_complexo", fields_for(AC, SG))
        self.assertNotIn("declarado_complexo", fields_for(AC, TRIBUNAL_ORGAO))
        self.assertNotIn("declarado_complexo", fields_for(CONDUTAS, SG))

    def test_the_sg_never_condemns_and_its_opinion_of_art_74_is_a_recommendation(self) -> None:
        sg = fields_for(CONDUTAS, SG)
        self.assertNotIn("condenacao", sg["decisao_resultado"])
        self.assertEqual(sg["recomendacao_sg"], ("arquivamento", "condenacao"))
        self.assertIn("condenacao", fields_for(CONDUTAS, TRIBUNAL_ORGAO)["decisao_resultado"])

    def test_a_party_asks_but_never_decides(self) -> None:
        party = fields_for(AC, PARTE)
        self.assertNotIn("decisao_resultado", party)
        self.assertNotIn("medida_preventiva", party)
        self.assertIn("prorrogacao_prazo_ac", party)

    def test_an_unknown_class_is_not_pruned_by_family(self) -> None:
        self.assertIn("conduta", fields_for(GERAL, SG))
        self.assertIn("rito", fields_for(GERAL, SG))

    def test_the_fast_track_drops_the_tribunal_phase_and_changes_the_schema_version(self) -> None:
        full, fast = reading_schema(AC, SG, COMPLETE), reading_schema(AC, SG, COMPLETE, without_tribunal_phase=True)
        self.assertIn("julgamento_tribunal", full["properties"]["atos"]["items"]["properties"]["ato"]["enum"])
        self.assertNotIn("julgamento_tribunal", fast["properties"]["atos"]["items"]["properties"]["ato"]["enum"])
        self.assertNotEqual(schema_version(AC, SG, COMPLETE, "motivo"), schema_version(AC, SG, COMPLETE, "motivo", without_tribunal_phase=True))
        self.assertEqual(schema_version(AC, SG, COMPLETE, "motivo"), schema_version(AC, SG, COMPLETE, "motivo"))

    def test_a_petition_carries_only_the_acts_a_party_performs(self) -> None:
        acts = reading_schema(AC, PARTE, PARTIES)["properties"]["atos"]["items"]["properties"]["ato"]["enum"]
        self.assertIn("pedido_prorrogacao_prazo", acts)
        self.assertNotIn("aprovacao_sem_restricoes_sg", acts)


class TextTests(unittest.TestCase):
    def test_the_signature_stamp_and_urls_are_not_sent(self) -> None:
        (page,) = clean_pages(("Aprovo. Documento assinado eletronicamente por Fulano, em 01/01/2026.\nVer https://sei.cade.gov.br/x código verificador 123",))
        self.assertNotIn("assinado eletronicamente", page)
        self.assertNotIn("https://", page)

    def test_a_dou_page_keeps_only_the_block_of_this_process(self) -> None:
        other = " ".join(f"Ato {n} de outro processo." for n in range(40))
        segments = reading_segments((other + "\n\nAto de Concentração nº 08700.000001/2026-01. Aprovado.\n\n" + other,), "publicacao_dou", "08700.000001/2026-01")
        self.assertLess(len(segments), 30)
        self.assertTrue(any("08700.000001/2026-01" in s.text for s in segments))

    def test_long_documents_are_cut_between_segments_with_numbers_over_the_whole_document(self) -> None:
        pieces = split_in_pieces([Segment(1, "a" * 500), Segment(1, "b" * 500), Segment(2, "c" * 500)], 1000)
        self.assertEqual([[s["id"] for s in piece] for piece in pieces], [[1, 2], [3]])

    def test_the_key_of_a_reading_changes_with_the_piece_size_but_not_with_anything_outside_it(self) -> None:
        pages = ("Trata-se de ato de concentração. Aprovo sem restrições.",)
        first, second = build_reading_packs(document(pages), ReadingScope(COMPLETE)), build_reading_packs(document(pages), ReadingScope(COMPLETE))
        bigger = build_reading_packs(document(pages), ReadingScope(COMPLETE, piece_chars=30_000))
        self.assertEqual(first[0]["pack_id"], second[0]["pack_id"])
        self.assertNotEqual(first[0]["pack_id"], bigger[0]["pack_id"])
        self.assertEqual(first[0]["para_o_modelo"], ["contexto", "documento", "pedaco", "trechos"])


class CheckTests(unittest.TestCase):
    def setUp(self) -> None:
        (self.pack,) = build_reading_packs(document(("Trata-se de ato de concentração. Aprovo sem restrições.",)), ReadingScope(COMPLETE))

    def test_a_value_outside_the_closed_list_and_a_segment_outside_the_pack_are_errors(self) -> None:
        check = check_reading(self.pack, answer(afirmacoes=[{"campo": "decisao_resultado", "valor": "reprovado", "trecho_id": 9, "prova": "Aprovo sem restrições",
                                                             "contexto": "o parecer reprova"}]))
        self.assertFalse(check.schema_ok)
        self.assertEqual((check.segments_valid, check.segments_asked), (1, 2))  # the category's segment exists, the assertion's does not

    def test_the_schema_sent_has_no_limit_structured_outputs_refuses_but_the_check_keeps_them(self) -> None:
        sent = json.dumps(self.pack["response_schema"])
        for keyword in ('"maxLength"', '"minLength"', '"minimum"', '"maximum"'):
            self.assertNotIn(keyword, sent)
        self.assertIn('"minimum"', json.dumps(self.pack["esquema_conferencia"]))
        check = check_reading(self.pack, answer(atos=[{**act("Aprovo sem restrições"), "trecho_id": 0}]))
        self.assertFalse(check.schema_ok)

    def test_a_good_answer_passes(self) -> None:
        check = check_reading(self.pack, answer(atos=[act("Aprovo sem restrições")]))
        self.assertEqual((check.schema_ok, check.errors, check.proofs_found), (True, [], 2))

    def test_every_item_and_the_category_need_a_proof_and_a_context(self) -> None:
        for missing in ("prova", "contexto"):
            item = {key: value for key, value in act("Aprovo sem restrições").items() if key != missing}
            self.assertIn(f"$.atos[0].{missing}: obrigatório", check_reading(self.pack, answer(atos=[item])).errors)
        without_category_proof = {key: value for key, value in answer().items() if key != "categoria_prova"}
        self.assertIn("$.categoria_prova: obrigatório", check_reading(self.pack, without_category_proof).errors)

    def test_a_proof_that_is_not_word_for_word_in_the_segment_it_cites_is_an_error(self) -> None:
        check = check_reading(self.pack, answer(atos=[act("Aprovo com restrições")]))
        self.assertTrue(check.schema_ok)
        self.assertEqual(check.errors, ["atos[0]: a prova não está, palavra por palavra, no trecho 2"])
        self.assertEqual(check.proofs_found, 1)  # the category's

    def test_accents_case_and_spacing_do_not_matter_but_one_word_is_not_a_proof(self) -> None:
        self.assertEqual(check_reading(self.pack, answer(atos=[act("aprovo  SEM restricoes")])).errors, [])
        self.assertEqual(check_reading(self.pack, answer(atos=[act("Aprovo")])).errors,
                         ["atos[0]: a prova precisa de ao menos 2 palavras copiadas do trecho 2"])

    def test_proof_holds_only_inside_the_segment(self) -> None:
        self.assertTrue(proof_holds("sem restrições", "Aprovo sem restrições."))
        self.assertFalse(proof_holds("restrições. Trata-se", "Aprovo sem restrições."))
        self.assertFalse(proof_holds("", "Aprovo sem restrições."))
        self.assertFalse(proof_holds("ovo sem", "Aprovo sem restrições."))  # whole words only
        self.assertTrue(proof_holds("Empresa A S.A.", "Requerentes: Empresa A S.A. e Empresa B Ltda."))


class StageTests(unittest.TestCase):
    def test_anchors_come_first_and_a_family_without_anchors_is_read_whole_at_once(self) -> None:
        self.assertTrue(in_stage(ANCHORS, AC, "edital"))
        self.assertFalse(in_stage(ANCHORS, AC, "oficio"))
        self.assertTrue(in_stage(REST, AC, "oficio"))
        self.assertTrue(in_stage(ANCHORS, GERAL, "oficio"))

    def test_the_fast_track_needs_the_approval_and_the_finality_and_nothing_that_opens_the_tribunal(self) -> None:
        connection = sqlite3.connect(":memory:")
        connection.executescript("CREATE TABLE cases (case_id INTEGER PRIMARY KEY);" + READING_DDL.replace(" STRICT", ""))
        connection.execute("INSERT INTO cases VALUES (1)")
        empty = {"TEXT": "", "INTEGER": 0, "REAL": 0.0}
        row = {name: empty[kind] for _, name, kind, *_ in connection.execute("PRAGMA table_info(case_ai_readings)")}
        row.update(id_leitura="l1", case_id=1, pedaco=1, pedacos=1, esquema_ok=1)
        connection.execute(f"INSERT INTO case_ai_readings ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})", list(row.values()))
        for order, act in enumerate(("aprovacao_sem_restricoes_sg", "transito_em_julgado"), start=1):
            connection.execute("INSERT INTO case_ai_reading_acts (id_leitura, ordem, ato, data, orgao, trecho_id, pagina, trecho, verificado)"
                               " VALUES ('l1', ?, ?, '', '', 1, 1, '', 1)", (order, act))
        self.assertEqual(case_scope(connection, 1, AC), (True, False))
        connection.execute("INSERT INTO case_ai_reading_acts (id_leitura, ordem, ato, data, orgao, trecho_id, pagina, trecho, verificado) VALUES ('l1', 3, 'avocacao', '', '', 1, 1, '', 1)")
        self.assertEqual(case_scope(connection, 1, AC), (False, False))


if __name__ == "__main__":
    unittest.main()
