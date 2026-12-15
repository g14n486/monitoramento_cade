import unittest
from datetime import date

from sei_collector.portal.search_parser import parse_search_form
from sei_collector.portal.search_query import build_partial_fields, build_search_request
from support import ISO_8859_1, fixture_bytes


class PartialFieldsTests(unittest.TestCase):
    """Expected strings were verified against the live portal (one filtered request)."""

    def test_type_and_period_follow_the_portal_script_order(self) -> None:
        self.assertEqual(
            build_partial_fields(type_code="100000513", start_date=date(2026, 11, 26), end_date=date(2026, 12, 8)),
            "id_tipo_proc:100000513 AND sta_prot:P AND dta_ger:[2026-11-26T00:00:00Z TO 2026-12-08T00:00:00Z]",
        )

    def test_process_number_is_reduced_to_a_wildcard_of_its_digits(self) -> None:
        self.assertEqual(
            build_partial_fields(number="08700.011814/2026-31"),
            "prot_pesq:*08700011814202631* AND sta_prot:P",
        )

    def test_no_filters_still_restrict_to_processes(self) -> None:
        self.assertEqual(build_partial_fields(), "sta_prot:P")


class SearchRequestTests(unittest.TestCase):
    def test_request_fills_visible_fields_and_the_submit_counter(self) -> None:
        form = parse_search_form("https://sei.cade.gov.br/sei/modulos/pesquisa/x.php", fixture_bytes("search_form.html"), ISO_8859_1)
        request = build_search_request(
            form, submit_count=2, type_code="100000513", start_date=date(2026, 11, 26), end_date=date(2026, 12, 8),
        )
        self.assertEqual(request.url, form.action_url)
        fields = request.fields
        self.assertEqual(fields["selTipoProcedimentoPesquisa"], "100000513")
        self.assertEqual((fields["txtDataInicio"], fields["txtDataFim"]), ("26/11/2026", "08/12/2026"))
        self.assertEqual(fields["click"], "2")
        self.assertIn("id_tipo_proc:100000513", fields["partialfields"])
        self.assertEqual(fields["chkSinProcessos"], "P")
        self.assertEqual(form.fields["partialfields"], "")  # the parsed form is not mutated


if __name__ == "__main__":
    unittest.main()
