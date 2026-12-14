import unittest

from case_timeline_builder.extraction.case_documents import CaseDocument
from case_timeline_builder.extraction.document_text import OK, DocumentText
from case_timeline_builder.extraction.footnotes import find_footnotes
from case_timeline_builder.extraction.values.citation_mentions import UNKNOWN_CLASS, class_from_label, find_citation_mentions
from case_timeline_extraction_helpers import analyze

# Shape of a real SEI technical note (Nota Técnica 14, AC 08700.000726/2021-08): markers in the body, notes before the signature.
TECHNICAL_NOTE = (
    "Nota Técnica nº 14/2021/CGAA2/SGA1/SG/CADE\n\n"
    "Em 26 de fevereiro de 2021, por meio do Despacho SG nº 279/2021[1], foi determinada a emenda.\n\n"
    "Os atos de concentração n° 08700.006656/2020-11 (Claro e Telefônica), dentre outros[2], tiveram por objeto a cessão onerosa.\n\n"
    "1. Lista numerada que não é nota.\n\n"
    "[1] Despacho SG nº 279/2021 (SEI 0882734).\n\n"
    "[2] Caso dos atos de concentração n° 08700.002975/2014-09 (Tim, Oi e Vivo); n° 08700.011507/2015-06 (Tim e Vivo).\n\n"
    " Documento assinado eletronicamente por Fulano, Coordenador-Geral, em 23/07/2021."
)


def document(text: str) -> CaseDocument:
    return CaseDocument("protocol:1", "1", "Nota Técnica 14", "nota_tecnica", "2021-07-23", "CGAA2", DocumentText(OK, (text,)), (text.lower(),))


class FootnoteTests(unittest.TestCase):
    def test_the_notes_section_is_the_final_numbered_run_called_from_the_body(self) -> None:
        layout = find_footnotes(TECHNICAL_NOTE)
        self.assertEqual([n.number for n in layout.notes], [1, 2])
        self.assertTrue(layout.notes[1].text.startswith("Caso dos atos de concentração"))
        self.assertNotIn("Documento assinado", layout.notes[1].text)

    def test_markers_without_note_lines_give_no_notes(self) -> None:
        layout = find_footnotes("Texto com chamada[1] e outra[2], mas as notas se perderam na extração.")
        self.assertEqual((layout.notes, layout.markers_in_body), ((), 2))

    def test_a_numbered_list_never_called_from_the_body_is_not_a_notes_section(self) -> None:
        self.assertEqual(find_footnotes("Itens:\n[1] primeiro\n[2] segundo").notes, ())


class CitationMentionTests(unittest.TestCase):
    def test_each_mention_says_body_or_footnote_and_the_class_the_text_gives(self) -> None:
        mentions = find_citation_mentions("08700.000726/2021-08", (document(TECHNICAL_NOTE),))
        found = {(m.cited_process, m.in_footnote, m.footnote_number, m.cited_class) for m in mentions}
        self.assertEqual(found, {("08700.006656/2020-11", False, None, "AC"), ("08700.002975/2014-09", True, 2, "AC"),
                                 ("08700.011507/2015-06", True, 2, "AC")})
        listed = next(m for m in mentions if m.cited_process == "08700.011507/2015-06")
        self.assertEqual(listed.class_basis, "lista: atos de concentração")
        self.assertIn("dentre outros[2]", listed.marker_excerpt)

    def test_a_long_enumeration_names_the_label_once_and_not_once_per_item(self) -> None:
        text = "os atos de concentração nº 08700.000001/2020-01; nº 08700.000002/2020-02; nº 08700.000003/2020-03; nº 08700.000004/2020-04."
        mentions = find_citation_mentions("08700.999999/2026-99", (document(text),))
        self.assertEqual({m.class_basis for m in mentions[1:]}, {"lista: atos de concentração"})

    def test_a_number_after_one_of_unknown_class_inherits_nothing(self) -> None:
        mentions = find_citation_mentions("08700.999999/2026-99", (document("processos 08700.000001/2020-01 e 08700.000002/2020-02."),))
        self.assertEqual({(m.cited_class, m.class_basis) for m in mentions}, {(UNKNOWN_CLASS, "")})

    def test_the_label_closest_to_the_number_wins_and_a_far_one_is_ignored(self) -> None:
        self.assertEqual(class_from_label("no âmbito do Processo Administrativo para Imposição de Sanções Processuais nº ")[0], "APAC")
        self.assertEqual(class_from_label("o Inquérito Administrativo nº ")[0], "IA")
        self.assertEqual(class_from_label("Ato de Concentração citado longe, com muitas outras palavras no meio, nº ")[0], UNKNOWN_CLASS)

    def test_the_case_own_number_is_never_a_citation(self) -> None:
        self.assertEqual(find_citation_mentions("08700.006656/2020-11", (document("Ato de Concentração nº 08700.006656/2020-11."),)), ())

    def test_the_analysis_reads_technical_notes_for_citations(self) -> None:
        analysis = analyze((("Nota Técnica 14", "2021-07-23"),), [[TECHNICAL_NOTE]])
        self.assertEqual(sum(m.in_footnote for m in analysis.citation_mentions), 2)
