import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from case_timeline_builder.analysis.case_analysis import analyze_case
from case_timeline_builder.domain.dictionaries import KIND_ECONOMIC_CONSULTANCY, KIND_LAW_FIRM, Dictionaries, Entity
from case_timeline_builder.extraction.text_store import TextStore
from case_timeline_builder.extraction.document_text import HTML_EXTRACTOR, NO_TEXT_LAYER, OK, UNREADABLE, extractor_for, pages_of, read_document_text
from case_timeline_builder.extraction.values.extractors import EXTRACTORS
from case_timeline_builder.domain.evidence_strength import DIRECT, INDICATION
from case_timeline_builder.extraction.third_parties.participations import BY_ALIAS, BY_DOMAIN, BY_NAME, BY_PERSON, UNDETERMINED
from case_timeline_extraction_helpers import FFU, SPORTS, analyze as shared_analyze, case_with
from case_timeline_fixtures import AC_ORDINARIO_LABEL, INQUERITO_LABEL

LCA = Entity("LCA Consultores", KIND_ECONOMIC_CONSULTANCY, ("LCA",), ("lca.com.br",), ("Maria da Silva Souza",))
XAVIER = Entity("Xavier Advogados", KIND_LAW_FIRM, (), ("xavier.adv.br",))
DICTIONARIES = Dictionaries(entities=(LCA, XAVIER))


def analyze(titles, texts=None, dictionaries=DICTIONARIES, **options):
    return shared_analyze(titles, texts, dictionaries, **options)


class PdfPageNumberTests(unittest.TestCase):
    """The page a value was read on is the page of the PDF: a blank page in the middle keeps its number."""

    def test_a_blank_page_in_the_middle_keeps_the_numbering_of_the_pages_after_it(self) -> None:
        self.assertEqual(pages_of("capa\f\fpágina três\f"), ("capa", "", "página três"))

    def test_the_empty_tail_after_the_last_page_break_is_not_a_page(self) -> None:
        self.assertEqual(pages_of("única\f"), ("única",))

    def test_blank_pages_at_the_end_are_dropped_they_number_nothing(self) -> None:
        self.assertEqual(pages_of("um\fdois\f\f  \f"), ("um", "dois"))


class ExtractorRegistryTests(unittest.TestCase):
    def test_every_sample_yields_a_value_and_no_negative_does(self) -> None:
        for extractor in EXTRACTORS:
            for sample in (*extractor.real_samples, *extractor.synthetic_positives):
                with self.subTest(extractor=extractor.extractor_id, sample=sample):
                    matches = [extractor.normalize(m) for m in extractor.pattern.finditer(sample)]
                    self.assertTrue(any(matches))
            for sample in extractor.negatives:
                with self.subTest(extractor=extractor.extractor_id, negative=sample):
                    self.assertFalse(any(extractor.normalize(m) for m in extractor.pattern.finditer(sample)))

    def test_normalized_values_are_canonical(self) -> None:
        by_id = {e.extractor_id: e for e in EXTRACTORS}
        value = lambda extractor_id, text: by_id[extractor_id].normalize(by_id[extractor_id].pattern.search(text))  # noqa: E731
        self.assertEqual(value("cnpj", "11222333000181"), "11.222.333/0001-81")
        self.assertEqual(value("cnae_com_pontos", "47.11-3-02"), "4711-3/02")
        self.assertEqual(value("oab_uf_depois", "OAB 123.456/sp"), "SP-123456")
        self.assertEqual(value("setor_declarado", "Setor econômico envolvido: comércio de carnes (CNAE 4634-6/01)"), "4634-6/01")
        self.assertEqual(value("setor_declarado", "Setores econômicos envolvidos: direitos de transmissão; e direitos de publicidade (CNAE 93.19-1-01)."), "9319-1/01")
        self.assertEqual(value("natureza_da_operacao", "Natureza da operação: Aquisição de controle. Setor"), "aquisição de controle")
        self.assertEqual(value("oab_uf_antes", "OAB/SP nº 98.765"), "SP-98765")


class DocumentTextTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def test_html_text_is_read_and_cached_by_the_file_hash(self) -> None:
        page = self.root / "a.html"
        page.write_text("<html><body><p>Parecer econômico elaborado pela LCA</p><script>x()</script></body></html>", encoding="utf-8")
        first = read_document_text(page, "html", "abc", TextStore(self.root / "cache"))
        page.unlink()
        again = read_document_text(page, "html", "abc", TextStore(self.root / "cache"))
        self.assertEqual((first.status, "LCA" in first.pages[0], "x()" in first.pages[0]), (OK, True, False))
        self.assertEqual(again, first)

    def test_a_text_stored_before_the_states_were_portuguese_is_read_with_todays_word(self) -> None:
        import json
        from case_timeline_builder.extraction.document_text import UNSUPPORTED_FORMAT, short_id
        store = TextStore(self.root / "textos")
        for sha256, old in (("a1", "no_text_layer"), ("b2", "unsupported_format")):
            extractor = extractor_for("html" if sha256 == "a1" else "zip")
            store.write(f"{sha256}.{short_id(extractor)}.json", json.dumps({"status": old, "pages": [], "extractor": extractor}))
        self.assertEqual((read_document_text(self.root / "x.html", "html", "a1", store).status,
                          read_document_text(self.root / "x.zip", "zip", "b2", store).status), (NO_TEXT_LAYER, UNSUPPORTED_FORMAT))

    def test_reading_states_are_stored_in_portuguese_and_the_proof_uses_the_same_word(self) -> None:
        from case_timeline_builder.extraction import document_proof, document_text
        self.assertEqual((document_text.NO_TEXT_LAYER, document_text.UNSUPPORTED_FORMAT, document_text.UNREADABLE),
                         ("sem_camada_de_texto", "formato_nao_suportado", "ilegivel"))
        self.assertEqual(document_proof.NO_TEXT_LAYER, document_text.NO_TEXT_LAYER)

    def test_a_missing_file_is_unreadable_and_not_cached(self) -> None:
        result = read_document_text(self.root / "nao-existe.pdf", "pdf", "def", TextStore(self.root / "cache"))
        self.assertEqual(result.status, UNREADABLE)
        self.assertEqual(list((self.root / "cache").glob("def*")), [])

    def test_the_text_says_which_extractor_produced_it(self) -> None:
        page = self.root / "c.html"
        page.write_text("<p>Parecer econômico elaborado pela LCA</p>", encoding="utf-8")
        self.assertEqual(read_document_text(page, "html", "jkl", TextStore(self.root / "cache")).extractor, HTML_EXTRACTOR)
        self.assertEqual(read_document_text(page, "html", "jkl", TextStore(self.root / "cache")).extractor, HTML_EXTRACTOR)

    def test_a_text_cached_by_another_extractor_is_read_again_not_reused(self) -> None:
        # A cache file from before the extractor was recorded: nobody knows which program wrote it.
        page = self.root / "d.html"
        page.write_text("<p>Texto atual do documento, lido agora</p>", encoding="utf-8")
        (self.root / "cache").mkdir()
        (self.root / "cache" / "mno.json").write_text('{"status": "ok", "pages": ["texto antigo de origem desconhecida"]}', encoding="utf-8")
        result = read_document_text(page, "html", "mno", TextStore(self.root / "cache"))
        self.assertEqual((result.pages, result.extractor), (("Texto atual do documento, lido agora",), HTML_EXTRACTOR))

    def test_the_pdf_extractor_names_the_program_its_version_and_its_options(self) -> None:
        extractor = extractor_for("pdf")
        self.assertTrue(extractor.startswith("pdftotext"), extractor)
        self.assertIn("-layout", extractor)
        self.assertEqual(extractor_for("zip"), "")

    def test_an_empty_text_layer_is_reported_as_such(self) -> None:
        page = self.root / "b.html"
        page.write_text("<html><body>   </body></html>", encoding="utf-8")
        self.assertEqual(read_document_text(page, "html", "ghi", TextStore(self.root / "cache")).status, NO_TEXT_LAYER)


class ObservationTests(unittest.TestCase):
    def test_a_cnae_on_the_line_of_one_party_is_tied_to_it(self) -> None:
        analysis = analyze((("Formulário de Notificação de AC", "2026-05-01"),),
                           [["Futebol Forte União - CNAE principal: 4711-3/02\nSports Media Entertainment S.A. - CNAE principal: 9319-1/01"]])
        cnaes = {(o.value, o.subject, o.subject_basis) for o in analysis.observations if o.kind == "cnae"}
        self.assertEqual(cnaes, {("4711-3/02", FFU, "mesma_linha"), ("9319-1/01", SPORTS, "mesma_linha")})

    def test_a_cnae_that_cannot_be_tied_is_kept_with_the_candidate_parties(self) -> None:
        text = "As requerentes são a Futebol Forte União e a Sports Media Entertainment S.A.\n\nCNAEs informados: 4711-3/02 e 9319-1/01."
        analysis = analyze((("Formulário de Notificação de AC", "2026-05-01"),), [[text]])
        orphans = [o for o in analysis.observations if o.kind == "cnae"]
        self.assertEqual({o.value for o in orphans}, {"4711-3/02", "9319-1/01"})
        for orphan in orphans:
            self.assertEqual((orphan.subject, orphan.subject_basis, orphan.candidates_scope), ("", "nenhuma", "documento"))
            self.assertEqual(set(orphan.candidates), {FFU, SPORTS})
            self.assertEqual((orphan.page, orphan.sei_document_id), (1, "1000"))

    def test_a_value_in_a_document_that_names_no_party_falls_back_to_the_parties_of_the_case(self) -> None:
        analysis = analyze((("Anexo 01", "2026-05-01"),), [["Código de atividade 4711-3/02."]])
        (orphan,) = [o for o in analysis.observations if o.kind == "cnae"]
        self.assertEqual((orphan.candidates, orphan.candidates_scope), ((FFU, SPORTS), "processo"))

    def test_documents_of_kinds_that_do_not_identify_parties_are_not_read(self) -> None:
        analysis = analyze((("Procuração", "2026-05-01"),), [["CNPJ 11.222.333/0001-81"]], dictionaries=Dictionaries())
        self.assertEqual(analysis.observations, ())

    def test_an_excerpt_never_keeps_the_user_part_of_an_email(self) -> None:
        analysis = analyze((("Formulário de Notificação de AC", "2026-05-01"),), [["Contato maria@lca.com.br CNPJ 11.222.333/0001-81"]])
        (cnpj,) = [o for o in analysis.observations if o.kind == "cnpj"]
        self.assertNotIn("maria@", cnpj.context)
        self.assertIn("***@lca.com.br", cnpj.context)

    def test_the_same_value_is_not_repeated_on_a_page(self) -> None:
        analysis = analyze((("Anexo 01", "2026-05-01"),), [["CNAE 4711-3/02 e de novo 4711-3/02"]])
        self.assertEqual(len([o for o in analysis.observations if o.kind == "cnae"]), 1)

    def test_documents_without_a_text_layer_are_reported_not_silently_skipped(self) -> None:
        analysis = analyze((("Formulário de Notificação de AC", "2026-05-01"),), [])
        self.assertEqual([(d.source_ref, d.text.status) for d in analysis.documents if d.text], [("protocol:1000", NO_TEXT_LAYER)])


class ParticipationTests(unittest.TestCase):
    def participations(self, analysis, entity_name="LCA Consultores"):
        return [p for p in analysis.participations if p.entity_name == entity_name]

    def test_a_consultancy_in_an_economic_opinion_is_tied_to_the_party_in_the_same_paragraph(self) -> None:
        text = "Parecer econômico elaborado pela LCA Consultores para a Futebol Forte União.\n\nA análise de mercado segue."
        analysis = analyze((("Anexo 01 (Parecer Econômico)", "2026-05-01"),), [[text]])
        (found,) = [p for p in self.participations(analysis) if p.source_kind == "texto_do_documento" and p.matched_by == BY_NAME]
        self.assertEqual((found.party_name, found.party_basis, found.evidence_strength), (FFU, "mesmo_paragrafo", DIRECT))
        self.assertEqual((found.sei_document_id, found.source_ref, found.page), ("1000", "protocol:1000", 1))

    def test_one_consultancy_for_both_parties_gives_one_row_per_party(self) -> None:
        text = "Estudo da LCA para a Futebol Forte União e para a Sports Media Entertainment."
        analysis = analyze((("Estudo Econômico", "2026-05-01"),), [[text]])
        beneficiaries = {p.party_name for p in self.participations(analysis) if p.source_kind == "texto_do_documento"}
        self.assertEqual(beneficiaries, {FFU, SPORTS})

    def test_a_party_named_only_elsewhere_in_the_document_is_tied_with_a_weaker_basis(self) -> None:
        text = "Parecer da LCA Consultores.\n\nAnálise do mercado de transmissão.\n\nRequerente: Sports Media Entertainment S.A."
        analysis = analyze((("Parecer Econômico", "2026-05-01"),), [[text]])
        (found,) = [p for p in self.participations(analysis) if p.source_kind == "texto_do_documento"]
        self.assertEqual((found.party_name, found.party_basis), (SPORTS, "mesmo_documento"))

    def test_without_any_party_the_beneficiary_is_undetermined_but_the_participation_is_kept(self) -> None:
        analysis = analyze((("Parecer Econômico", "2026-05-01"),), [["Parecer elaborado pela LCA."]], parties=())
        (found,) = [p for p in self.participations(analysis) if p.source_kind == "texto_do_documento"]
        self.assertEqual((found.party_name, found.party_basis, found.matched_by), (None, UNDETERMINED, BY_ALIAS))

    def test_a_person_of_the_dictionary_counts_as_the_entity(self) -> None:
        analysis = analyze((("Estudo Econômico", "2026-05-01"),), [["Elaborado por Maria da Silva Souza para a Futebol Forte União."]])
        self.assertIn(BY_PERSON, {p.matched_by for p in self.participations(analysis)})

    def test_the_title_of_any_document_counts_and_names_the_document(self) -> None:
        analysis = analyze((("Anexo Doc. LCA Consultores", "2026-05-01"),))
        (found,) = self.participations(analysis)
        self.assertEqual((found.source_kind, found.sei_document_id, found.evidence_strength), ("titulo_do_documento", "1000", DIRECT))

    def test_an_email_domain_in_an_access_movement_is_only_an_indication_and_hides_the_user(self) -> None:
        movement = ("Disponibilizado acesso externo para Maria Souza (maria@xavier.adv.br) até 11/01/2040", "2026-05-03T10:00:00")
        analysis = analyze((), movements=(movement,))
        (found,) = self.participations(analysis, "Xavier Advogados")
        self.assertEqual((found.matched_by, found.matched_text, found.evidence_strength, found.source_kind), (BY_DOMAIN, "@xavier.adv.br", INDICATION, "andamento"))
        self.assertNotIn("maria@", found.context + found.source_title)

    def test_only_documents_that_make_sense_for_the_kind_of_case_are_read(self) -> None:
        text = "Parecer da LCA para a Futebol Forte União."
        read_in_ac = analyze((("Despacho Ordinatório", "2026-05-01"),), [[text]])
        read_in_conduct = analyze((("Defesa Exemplo", "2026-05-01"),), [[text]], type_label=INQUERITO_LABEL)
        self.assertEqual([p for p in read_in_ac.participations if p.source_kind == "texto_do_documento"], [])
        self.assertTrue([p for p in read_in_conduct.participations if p.source_kind == "texto_do_documento"])

    def test_cancelled_documents_are_not_read(self) -> None:
        case, read_text = case_with((("Parecer Econômico", "2026-05-01"),), [["Parecer da LCA."]])
        case = replace(case, protocols=tuple(replace(p, is_cancelled=True) for p in case.protocols))
        self.assertEqual([p for p in analyze_case(case, DICTIONARIES, read_text).participations if p.source_kind == "texto_do_documento"], [])


class InterestedPartiesTests(unittest.TestCase):
    def rows(self, analysis):
        return {e.value["nome"]: e.value for e in analysis.entries if e.variable == "partes_interessadas"}

    def test_the_role_comes_from_the_kind_of_case_and_is_flagged_as_a_hypothesis(self) -> None:
        in_ac = self.rows(analyze((), type_label=AC_ORDINARIO_LABEL))
        in_conduct = self.rows(analyze((), type_label=INQUERITO_LABEL))
        self.assertEqual((in_ac[FFU]["papel"], in_conduct[FFU]["papel"]), ("requerente", "denunciante_ou_representada"))
        self.assertTrue(in_ac[FFU]["papel_base"].startswith("hipotese"))

    def test_cnaes_come_only_from_values_the_documents_tie_to_the_party(self) -> None:
        text = "Sports Media Entertainment S.A. - CNAE 9319-1/01"
        rows = self.rows(analyze((("Formulário de Notificação de AC", "2026-05-01"),), [[text]]))
        self.assertEqual((rows[FFU]["cnaes"], rows[FFU]["cnaes_origem"]), ("", ""))
        self.assertEqual((rows[SPORTS]["cnaes"], rows[SPORTS]["cnaes_origem"]), ("9319-1/01", "documento"))

    def test_cnaes_that_could_not_be_tied_are_listed_as_candidates_of_each_possible_party(self) -> None:
        text = "As requerentes são a Futebol Forte União e a Sports Media Entertainment S.A.\n\nCNAE: 7311-4/00."
        rows = self.rows(analyze((("Formulário de Notificação de AC", "2026-05-01"),), [[text]]))
        self.assertEqual((rows[SPORTS]["cnaes"], rows[SPORTS]["cnaes_candidatos"]), ("", "7311-4/00"))
        self.assertEqual(rows[FFU]["cnaes_candidatos"], "7311-4/00")


if __name__ == "__main__":
    unittest.main()
