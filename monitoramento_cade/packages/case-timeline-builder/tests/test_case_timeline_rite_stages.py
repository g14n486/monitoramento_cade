"""An AC is searched by what its documents already proved: a case already in ordinary rite is not searched for a conversion to ordinary."""

import unittest

from case_timeline_extraction_helpers import analyze

ORDINARY_PARECER = "EMENTA: Ato de Concentração. Rito Ordinário. Lei nº 12.529/2011. Exemplo S.A."
SUMMARY_PARECER = "Ementa: Ato de Concentração. Lei nº 12.529/2011. Procedimento Sumário. Requerentes: Exemplo S.A."
CONVERSION = "Pelo exposto, determino a conversão do rito sumário para o ordinário, nos termos do Regimento."


def text_events(*documents):
    """(title, date, page text) per document, in any order: the events read from the texts, oldest first."""
    analysis = analyze(tuple((title, date) for title, date, _ in documents), [[text] for _, _, text in documents])
    return [(e.event_type, e.to_value, e.occurred_on) for e in analysis.events if e.source_kind == "texto_do_documento"]


class RiteStageTests(unittest.TestCase):
    def test_a_case_already_proved_ordinary_is_not_searched_for_a_conversion_to_ordinary(self) -> None:
        events = text_events(("Parecer 11", "2026-03-01", ORDINARY_PARECER), ("Despacho SG 12", "2026-05-01", CONVERSION))
        self.assertEqual(events, [("rito_adotado", "ordinario", "2026-03-01")])

    def test_a_case_proved_summary_is_searched_for_its_conversion(self) -> None:
        events = text_events(("Parecer 11", "2026-03-01", SUMMARY_PARECER), ("Despacho SG 12", "2026-05-01", CONVERSION))
        self.assertIn(("rito_convertido", "ordinario", "2026-05-01"), events)

    def test_only_documents_before_the_conversion_count_an_ordinary_rite_adopted_later_does_not_hide_it(self) -> None:
        events = text_events(("Parecer 30", "2026-09-01", ORDINARY_PARECER), ("Despacho SG 12", "2026-05-01", CONVERSION))
        self.assertIn(("rito_convertido", "ordinario", "2026-05-01"), events)

    def test_with_no_rite_proved_the_conversion_is_searched_even_if_the_cadastral_type_says_ordinary(self) -> None:
        """The fixture's cadastral type is "Ordinário", read at collection, after any conversion: it must not hide one."""
        self.assertEqual(text_events(("Despacho SG 12", "2026-05-01", CONVERSION)), [("rito_convertido", "ordinario", "2026-05-01")])


if __name__ == "__main__":
    unittest.main()
