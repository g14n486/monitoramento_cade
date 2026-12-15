import tempfile
import unittest
from pathlib import Path

from cade_case_store.case_repository import CaseRepository
from cade_case_store.database import initialize_schema, open_database
from cade_case_store.models import DiscoveredCase
from case_timeline_ai_filler.answers.answer_validation import REJECTED, VALID, validate_answer
from case_timeline_ai_filler.packs.citation_packs import build_citation_packs
from case_timeline_ai_filler.packs.pack_builder import build_packs
from case_timeline_ai_filler.answers.producer import Producer
from case_timeline_ai_filler.storage.proposal_storage import list_proposals, promote, save_verdict
from case_timeline_ai_filler.storage.proposal_tables import ensure_ai_tables
from case_timeline_builder.domain.dictionaries import Dictionaries
from case_timeline_builder.storage.timeline_tables import ensure_timeline_tables

NUMBER, FORMATTED = "08700000726202108", "08700.000726/2021-08"
CITED = "08700.002975/2014-09"
NOTE = "Caso dos atos de concentração n° 08700.002975/2014-09 (Tim, Oi e Vivo), em que o Tribunal aprovou a cessão de radiofrequências."
CALL = "Os atos de concentração dessa natureza, dentre outros[35], tiveram por objeto a cessão onerosa de direitos de uso."


class CitationPackTests(unittest.TestCase):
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
        self.connection.execute("INSERT INTO case_timeline_documents (case_id, source_ref, sei_document_id, document_kind, title, document_date, text_status, pages, author_role) VALUES (?, 'protocol:1', '0936624', 'nota_tecnica', 'Nota Técnica 14', '2021-07-23', 'ok', 1,"
                                " 'superintendencia_geral')", (case_id,))
        for position, in_note in ((100, 1), (900, 1)):
            self.connection.execute("INSERT INTO case_timeline_citation_mentions VALUES (?, ?, 'protocol:1', 1, ?, ?, 35, 'AC', 'atos de concentração', ?, ?)",
                                    (case_id, CITED, position, in_note, NOTE, CALL))
        self.connection.commit()

    def test_one_dossier_per_cited_process_with_counted_signals_and_literal_excerpts(self) -> None:
        (pack,) = build_citation_packs(self.connection)
        signals = pack["citacao"]["sinais"]
        self.assertEqual((signals["mentions"], signals["footnote_mentions"], signals["footnote_mentions_in_technical_notes"], signals["cited_class"]),
                         (2, 2, 2, "AC"))
        self.assertEqual([p["text"] for p in pack["pages"]], [NOTE, CALL])  # each literal excerpt once: the note, then the sentence that calls it
        self.assertEqual(pack["citacao"]["trechos"][0]["onde"], "nota_de_rodape")
        self.assertEqual(pack["document"]["source_ref"], f"citation:{CITED}")

    def test_the_dossier_is_part_of_every_export_and_alone_when_asked_for(self) -> None:
        both = build_packs(self.connection, Dictionaries(), lambda protocol: None).packs
        only = build_packs(self.connection, Dictionaries(), lambda protocol: None, variable="jurisprudencia").packs
        self.assertEqual([p["variable"] for p in both], ["jurisprudencia"])
        self.assertEqual(len(only), 1)

    def test_a_checked_answer_is_stored_shown_next_to_the_signals_and_confirmed_by_a_person(self) -> None:
        (pack,) = build_citation_packs(self.connection)
        answer = {"funcao": "precedente_de_merito", "materia": "efeitos_concorrenciais", "uso": "segue"}
        self.assertEqual(validate_answer(pack, {"answer": {**answer, "uso": "talvez"}, "quote": "o Tribunal aprovou a cessão", "page": 1}).status, REJECTED)
        verdict = validate_answer(pack, {"answer": answer, "quote": "em que o Tribunal aprovou a cessão de radiofrequências", "page": 1})
        self.assertEqual(verdict.status, VALID)
        save_verdict(self.connection, pack, verdict, Producer("claude-haiku-5-5"))
        (proposal,) = list_proposals(self.connection, variable="jurisprudencia")
        self.assertFalse(proposal["stale"])
        row = self.connection.execute("SELECT funcao, uso, footnote_mentions FROM v_case_ai_citation_assessments").fetchone()
        self.assertEqual(tuple(row), ("precedente_de_merito", "segue", 2))
        promote(self.connection, NUMBER, str(pack["pack_id"]), "revisora")
        self.assertEqual(list_proposals(self.connection, variable="jurisprudencia")[0]["status"], "promovida")
