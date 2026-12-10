import unittest

from sei_collector.errors import CasePageMismatchError, HtmlParseError, InvalidDocumentError
from sei_collector.portal.http_models import HttpResponse
from sei_collector.portal.case_page_parser import detect_document_format, parse_case_page
from sei_collector.portal.search_parser import parse_search_form, parse_search_results_page
from support import CASE_NORMALIZED, CASE_NUMBER, ISO_8859_1, fixture_bytes

SEARCH_URL = "https://sei.cade.gov.br/sei/modulos/pesquisa/md_pesq_processo_pesquisar.php"
CASE_URL = "https://sei.cade.gov.br/sei/modulos/pesquisa/md_pesq_processo_exibir.php?token"


class SearchFormTests(unittest.TestCase):
    def test_form_exposes_hidden_filter_fields_and_process_types(self) -> None:
        form = parse_search_form(SEARCH_URL, fixture_bytes("search_form.html"), ISO_8859_1)
        self.assertIn("100000513", [t.code for t in form.case_types])
        self.assertIn("Finalístico: Ato de Concentração Sumário", [t.label for t in form.case_types])
        self.assertEqual(form.fields["chkSinProcessos"], "P")
        self.assertEqual(form.fields["partialfields"], "")
        self.assertEqual(form.fields["click"], "0")
        self.assertTrue(form.action_url.startswith("https://sei.cade.gov.br/sei/modulos/pesquisa/md_pesq_processo_pesquisar.php?"))

    def test_page_without_search_form_is_rejected(self) -> None:
        with self.assertRaises(HtmlParseError):
            parse_search_form(SEARCH_URL, b"<html><body>Broken</body></html>")


class SearchResultsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.page = parse_search_results_page(
            SEARCH_URL, fixture_bytes("search_results.html"),
            expected_first=1, sei_type_code="100000513", charset=ISO_8859_1,
        )

    def test_records_carry_number_type_unit_and_inclusion_date(self) -> None:
        first = self.page.cases[0]
        self.assertEqual(first.formatted_number, CASE_NUMBER)
        self.assertEqual(first.normalized_number, CASE_NORMALIZED)
        self.assertEqual(first.sei_type_label, "Finalístico: Ato de Concentração Sumário")
        self.assertEqual(first.sei_type_code, "100000513")
        self.assertEqual(first.inclusion_date, "2026-12-04")
        self.assertTrue(first.unit)
        self.assertTrue(first.unit_name)
        self.assertTrue(first.public_url.startswith("https://sei.cade.gov.br/sei/modulos/pesquisa/md_pesq_processo_exibir.php?"))

    def test_counter_and_next_page_link_drive_pagination(self) -> None:
        self.assertEqual(len(self.page.cases), 3)
        self.assertEqual(self.page.total, 5)
        self.assertIn("inicio=3", self.page.next_url)

    def test_counter_that_disagrees_with_expected_offset_is_rejected(self) -> None:
        with self.assertRaises(HtmlParseError):
            parse_search_results_page(SEARCH_URL, fixture_bytes("search_results.html"), expected_first=4, charset=ISO_8859_1)

    def test_empty_marker_yields_no_cases(self) -> None:
        empty = parse_search_results_page(
            SEARCH_URL, b'<div class="sem-resultado">Nenhum</div>', expected_first=1,
        )
        self.assertEqual((empty.total, empty.cases), (0, ()))


class CasePageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.case = parse_case_page(CASE_URL, fixture_bytes("case_page.html"), CASE_NORMALIZED, ISO_8859_1)

    def test_autuacao_fields(self) -> None:
        self.assertEqual(self.case.sei_case_id, "1993174")
        self.assertEqual(self.case.sei_type_label, "Finalístico: Ato de Concentração Sumário")
        self.assertEqual(self.case.registration_date, "2026-12-04")
        self.assertEqual(self.case.interested_parties, ("Modec Holdings Netherlands B.V.", "Mitsubishi Corporation"))

    def test_protocol_list_has_type_dates_unit_and_download_link(self) -> None:
        self.assertEqual(len(self.case.protocols), 12)
        first = self.case.protocols[0]
        self.assertEqual(
            (first.sei_document_id, first.document_type, first.document_date, first.registration_date, first.unit),
            ("1861447", "Notificação de Ato de Concentração", "2026-12-04", "2026-12-04", "PROT"),
        )
        self.assertEqual(first.unit_name, "Protocolo")
        self.assertEqual(first.access_status, "public")
        self.assertIn("md_pesq_documento_consulta_externa.php?", first.public_url)

    def test_movements_are_iso_dated_categorized_and_keep_the_portal_row_id(self) -> None:
        self.assertEqual(len(self.case.movements), 63)
        newest = self.case.movements[0]
        self.assertEqual((newest.sei_movement_id, newest.occurred_at, newest.unit), ("23867851", "2026-12-08T11:35:00", "DIAP"))
        self.assertEqual(newest.unit_name, "Divisão de Acompanhamento Processual")
        self.assertEqual(newest.event_category, "unit_transfer")
        self.assertEqual(len({m.sei_movement_id for m in self.case.movements}), 63)

    def test_movement_analysis_is_applied_to_the_page(self) -> None:
        granted = [a for a in self.case.external_accesses if a.access_status == "granted"]
        self.assertEqual(len(granted), 9)  # one lawyer was granted access twice
        self.assertEqual(len({a.email for a in granted}), 8)
        self.assertEqual({a.email_domain for a in granted}, {"escritorio.example"})
        appendix = [r for r in self.case.related_cases if r.relation_type == "restricted_appendix"]
        self.assertEqual([r.formatted_number for r in appendix], ["08700.011815/2026-86"])
        self.assertEqual(self.case.case_status, "active")

    def test_page_for_another_process_is_rejected(self) -> None:
        with self.assertRaises(CasePageMismatchError):
            parse_case_page(CASE_URL, fixture_bytes("case_page.html"), "08700000001202600", ISO_8859_1)

    def test_listed_row_count_must_match_the_caption(self) -> None:
        text = fixture_bytes("case_page.html").decode(ISO_8859_1).replace("(12 registros)", "(13 registros)")
        with self.assertRaises(HtmlParseError):
            parse_case_page(CASE_URL, text.encode(ISO_8859_1), CASE_NORMALIZED, ISO_8859_1)

    def test_accents_survive_only_when_the_declared_charset_is_used(self) -> None:
        mislabeled = parse_case_page(CASE_URL, fixture_bytes("case_page.html"), CASE_NORMALIZED, "utf-8")
        self.assertNotEqual(mislabeled.sei_type_label, self.case.sei_type_label)


class DocumentFormatTests(unittest.TestCase):
    def test_pdf_html_and_stub_detection(self) -> None:
        self.assertEqual(detect_document_format(HttpResponse("https://x", b"%PDF-1.7\n...", "application/pdf")), "pdf")
        self.assertEqual(detect_document_format(HttpResponse("https://x", b"<html>ok</html>", "text/html")), "html")
        with self.assertRaises(InvalidDocumentError):
            detect_document_format(HttpResponse("https://x", b"<html>Not a PDF</html>", "application/pdf"))
