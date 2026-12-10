import tempfile
import unittest
from pathlib import Path

from case_timeline_ai_filler.answers.answer_import import evaluate_answers
from case_timeline_ai_filler.answers.answer_validation import NO_ANSWER, VALID
from case_timeline_ai_filler.answers.producer import Producer
from case_timeline_ai_filler.cloze.item_variables import DICTIONARY_TERM_VARIABLE
from case_timeline_ai_filler.cloze.questions.dictionary_term import term_candidates
from case_timeline_ai_filler.dictionary_suggestions import suggest_terms
from case_timeline_ai_filler.packs.pack_builder import build_packs
from case_timeline_ai_filler.storage.proposal_storage import save_verdict
from case_timeline_builder.dictionary_suggestions.suggestion_file import read_suggestions
from case_timeline_builder.domain.dictionaries import KIND_ECONOMIC_CONSULTANCY, Dictionaries, Entity
from case_timeline_builder.extraction.document_text import OK, DocumentText
from test_cloze_items import NUMBER, PAGES, ItemQuestionTestCase

LCA = Entity("LCA Consultores", KIND_ECONOMIC_CONSULTANCY, aliases=("LCA",), domains=("lcaconsultores.com.br",))
DICTIONARIES = Dictionaries(entities=(LCA,))
DISCOVERY_PAGES = (*PAGES[:2], PAGES[2] + "\n\nA equipe da LCA Consultoria Econômica (contato: ana@lcaeconomia.com.br; cópia a joao@gmail.com"
                                          " e a maria@lcaconsultores.com.br) respondeu ao ofício.")


class TermCandidateTests(unittest.TestCase):
    def test_longer_names_starting_with_a_known_term_and_unknown_email_domains_are_candidates_but_known_and_webmail_ones_are_not(self) -> None:
        candidates = term_candidates(DISCOVERY_PAGES[2], LCA, DICTIONARIES)
        self.assertEqual([(c.form, c.value) for c in candidates], [("nome", "LCA Consultoria Econômica"), ("dominio", "lcaeconomia.com.br")])


class DictionaryTermTests(ItemQuestionTestCase):
    def packs(self, variable: str = DICTIONARY_TERM_VARIABLE):
        return build_packs(self.connection, DICTIONARIES, lambda protocol: DocumentText(OK, DISCOVERY_PAGES), normalized_number=NUMBER,
                           variable=variable).packs

    def answer(self, pack, relation: str):
        cited = [s["id"] for s in pack["trechos"] if str(pack["ancoras"]["textos"][0]) in s["texto"]]
        ((_, _, verdict),) = evaluate_answers([pack], [{"pack_id": pack["pack_id"], "answer": {"relacao": relation}, "provas": cited}]).answered
        return verdict

    def test_each_candidate_is_one_question_anchored_on_the_candidate_itself(self) -> None:
        packs = self.packs()
        self.assertEqual([p["dados"]["termo_encontrado"] for p in packs], ["LCA Consultoria Econômica", "lcaeconomia.com.br"])
        self.assertTrue(all(p["document"]["source_ref"].startswith("protocol:1000#descoberta:LCA Consultores:") for p in packs))

    def test_another_name_of_the_entity_becomes_an_alias_and_its_domain_a_domain(self) -> None:
        name, domain = self.packs()
        self.assertEqual(self.answer(name, "outro_nome_da_entidade").answer,
                         {"entidade": "LCA Consultores", "tipo_entidade": KIND_ECONOMIC_CONSULTANCY, "campo": "apelido", "valor": "LCA Consultoria Econômica"})
        self.assertEqual(self.answer(domain, "dominio_da_entidade").answer["campo"], "dominio")

    def test_a_name_of_another_organization_suggests_nothing(self) -> None:
        name, _ = self.packs()
        verdict = self.answer(name, "nome_de_outra_organizacao")
        self.assertEqual(verdict.status, NO_ANSWER)

    def test_valid_answers_become_pending_suggestions_once_with_their_evidence(self) -> None:
        name, _ = self.packs()
        verdict = self.answer(name, "outro_nome_da_entidade")
        self.assertEqual(verdict.status, VALID)
        save_verdict(self.connection, name, verdict, Producer("claude-haiku-5-5", "claude-haiku-5-5"))
        with tempfile.TemporaryDirectory() as directory:
            dict_dir = Path(directory)
            self.assertEqual(suggest_terms(self.connection, dict_dir, DICTIONARIES)["novas"], 1)
            self.assertEqual(suggest_terms(self.connection, dict_dir, DICTIONARIES)["novas"], 0)
            (suggestion,) = read_suggestions(dict_dir)
        self.assertEqual((suggestion.entity, suggestion.field, suggestion.value, suggestion.decision), ("LCA Consultores", "apelido", "LCA Consultoria Econômica", ""))
        self.assertEqual((suggestion.page, suggestion.document), (3, "1000"))
        self.assertIn("LCA Consultoria Econômica", suggestion.excerpt)
        self.assertIn("claude-haiku-5-5", suggestion.origin)


if __name__ == "__main__":
    unittest.main()
