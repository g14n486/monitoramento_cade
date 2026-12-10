import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from cade_case_store.database import open_database
from case_timeline_builder.dictionary_suggestions.apply import SuggestionError, apply_decisions
from case_timeline_builder.dictionary_suggestions.entity_csv import add_entity, add_term
from types import SimpleNamespace

from case_timeline_builder.dictionary_suggestions.impact import suggestion_impacts, with_suggestions
from case_timeline_builder.dictionary_suggestions.memory import new_suggestions
from case_timeline_builder.dictionary_suggestions.suggestion import Suggestion
from case_timeline_builder.dictionary_suggestions.suggestion_file import SUGGESTIONS_FILE, append_suggestions, read_suggestions
from case_timeline_builder.dictionary_versions.version_store import changes_of_version, ensure_dictionary_tables
from case_timeline_builder.dictionary_versions.versioning import version_dictionary
from case_timeline_builder.domain.dictionaries import KIND_ECONOMIC_CONSULTANCY, KIND_LAW_FIRM, load_dictionaries

HEADER = "nome;apelidos;dominios;pessoas"
CONSULTANCIES = "﻿" + HEADER + "\r\nLCA Consultores;LCA;lcaconsultores.com.br;Bernard Appy\r\n" + '"Tendências";;;"Ana Maria\r\nSilva"\r\n'


def suggestion(field="apelido", value="LCA Consultoria", entity="LCA Consultores", kind=KIND_ECONOMIC_CONSULTANCY, decision="") -> Suggestion:
    return Suggestion(entity=entity, entity_kind=kind, field=field, value=value, case_number="08700.000001/2026-00", document="1000", page=3,
                      excerpt="estudo elaborado pela LCA Consultoria", origin="claude-haiku-5-5 (dicionario 1)", decision=decision)


class EntityCsvTests(unittest.TestCase):
    def test_adding_a_term_changes_only_that_row_and_keeps_bom_delimiter_line_ends_and_multiline_cells(self) -> None:
        changed = add_term(CONSULTANCIES, "lca consultores", "apelidos", "LCA Consultoria")
        self.assertEqual(changed, CONSULTANCIES.replace("LCA Consultores;LCA;", "LCA Consultores;LCA|LCA Consultoria;"))

    def test_a_new_entity_is_a_new_row_at_the_end_and_a_missing_file_gets_the_header(self) -> None:
        self.assertTrue(add_entity(CONSULTANCIES, "GO Associados").endswith('Silva"\r\nGO Associados;;;\r\n'))
        self.assertEqual(add_entity("", "Pinheiro Neto Advogados"), HEADER + "\nPinheiro Neto Advogados;;;\n")


class SuggestionFileTestCase(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.dict_dir = Path(directory.name)
        (self.dict_dir / "consultorias_economicas.csv").write_text(CONSULTANCIES, encoding="utf-8", newline="")

    def decide(self, decision: str) -> None:
        (only,) = read_suggestions(self.dict_dir)
        text = (self.dict_dir / SUGGESTIONS_FILE).read_text(encoding="utf-8")
        (self.dict_dir / SUGGESTIONS_FILE).write_text(text.replace(f";{only.origin};;", f";{only.origin};{decision};"), encoding="utf-8")


class ApplyTests(SuggestionFileTestCase):
    def test_suggestions_round_trip_through_the_file_with_the_decision_empty(self) -> None:
        append_suggestions(self.dict_dir, [suggestion()])
        (read,) = read_suggestions(self.dict_dir)
        self.assertEqual((read.value, read.decision, read.page), ("LCA Consultoria", "", 3))

    def test_applying_without_a_suggestions_file_creates_none(self) -> None:
        self.assertEqual(apply_decisions(self.dict_dir)["aplicadas"], 0)
        self.assertFalse((self.dict_dir / SUGGESTIONS_FILE).exists())

    def test_an_accepted_alias_enters_the_dictionary_and_the_decision_is_recorded(self) -> None:
        append_suggestions(self.dict_dir, [suggestion()])
        self.decide("aceitar")
        summary = apply_decisions(self.dict_dir)
        self.assertEqual(summary["aplicadas"], 1)
        (entity, _) = load_dictionaries(self.dict_dir).entities
        self.assertEqual(entity.aliases, ("LCA", "LCA Consultoria"))
        self.assertEqual(read_suggestions(self.dict_dir)[0].decision, "aceita")

    def test_a_new_law_firm_goes_to_its_own_file(self) -> None:
        append_suggestions(self.dict_dir, [suggestion("entidade", "Pinheiro Neto Advogados", "Pinheiro Neto Advogados", KIND_LAW_FIRM)])
        self.decide("aceitar")
        apply_decisions(self.dict_dir)
        self.assertIn("Pinheiro Neto Advogados", [e.name for e in load_dictionaries(self.dict_dir).entities if e.kind == KIND_LAW_FIRM])

    def test_nothing_accepted_leaves_the_dictionary_files_byte_for_byte(self) -> None:
        append_suggestions(self.dict_dir, [suggestion()])
        self.decide("rejeitar")
        apply_decisions(self.dict_dir)
        self.assertEqual((self.dict_dir / "consultorias_economicas.csv").read_bytes().decode("utf-8"), CONSULTANCIES)
        self.assertEqual(read_suggestions(self.dict_dir)[0].decision, "rejeitada")

    def test_an_unknown_decision_is_an_error_naming_the_line_and_nothing_is_written(self) -> None:
        append_suggestions(self.dict_dir, [suggestion()])
        self.decide("talvez")
        with self.assertRaisesRegex(SuggestionError, "linha 2"):
            apply_decisions(self.dict_dir)
        self.assertIn(";talvez;", (self.dict_dir / SUGGESTIONS_FILE).read_text(encoding="utf-8"))

    def test_an_accepted_term_that_breaks_the_dictionary_is_refused_whole(self) -> None:
        append_suggestions(self.dict_dir, [suggestion("pessoa", "Appy")])  # a person needs name and surname
        self.decide("aceitar")
        with self.assertRaises(SuggestionError):
            apply_decisions(self.dict_dir)
        self.assertEqual((self.dict_dir / "consultorias_economicas.csv").read_bytes().decode("utf-8"), CONSULTANCIES)


class MemoryTests(SuggestionFileTestCase):
    def test_a_suggestion_already_made_already_in_the_dictionary_or_removed_before_is_not_made_again(self) -> None:
        append_suggestions(self.dict_dir, [suggestion(decision="rejeitada")])
        dictionaries = load_dictionaries(self.dict_dir)
        candidates = [suggestion(), suggestion(value="LCA"), suggestion(value="LCA Economia"), suggestion(value="Tendências Consultoria")]
        fresh = new_suggestions(candidates, read_suggestions(self.dict_dir), dictionaries, removed_terms={("LCA Consultores", "apelido", "Tendências Consultoria")})
        self.assertEqual([s.value for s in fresh], ["LCA Economia"])

    def test_the_trial_dictionary_holds_the_suggested_terms(self) -> None:
        trial = with_suggestions(load_dictionaries(self.dict_dir), [suggestion(), suggestion("entidade", "GO Associados", "GO Associados")])
        self.assertIn("LCA Consultoria", next(e for e in trial.entities if e.name == "LCA Consultores").aliases)
        self.assertIn("GO Associados", [e.name for e in trial.entities])


class ImpactTests(unittest.TestCase):
    @staticmethod
    def found(matched_text: str, page: int):
        return SimpleNamespace(entity_name="LCA Consultores", matched_text=matched_text, source_ref="protocol:9", sei_document_id="9", page=page)

    def analyze(self, case, dictionaries, read_text):
        """Like the build: with the longer alias, a mention "LCA" already found is now found as "LCA Consultoria" (the longest match wins)."""
        trial = "LCA Consultoria" in dictionaries.entities[0].aliases
        if case.formatted_number.endswith("01/2026-00"):
            return SimpleNamespace(participations=[self.found("LCA CONSULTORIA" if trial else "LCA", 2)])
        return SimpleNamespace(participations=[self.found("LCA CONSULTORIA", 5)] if trial else [])

    def test_only_participations_the_current_dictionary_does_not_find_are_credited_to_the_suggestion(self) -> None:
        cases = [SimpleNamespace(formatted_number="08700.000001/2026-00"), SimpleNamespace(formatted_number="08700.000002/2026-00")]
        dictionaries = load_dictionaries_from_text(CONSULTANCIES)
        (impact,) = suggestion_impacts(cases, dictionaries, read_text=None, suggestions=[suggestion()], analyze=self.analyze).values()
        self.assertEqual((impact.participations, impact.cases), (1, 1))
        self.assertEqual(impact.examples, "08700.000002/2026-00 doc 9 p.5: LCA CONSULTORIA")

    def test_what_the_last_build_found_is_used_instead_of_analyzing_again_with_the_current_dictionary(self) -> None:
        cases = [SimpleNamespace(formatted_number="08700.000001/2026-00"), SimpleNamespace(formatted_number="08700.000002/2026-00")]
        analyzed = []

        def analyze(case, dictionaries, read_text):
            analyzed.append(case.formatted_number)
            return self.analyze(case, dictionaries, read_text)
        already_found = {"08700.000001/2026-00": {("lca consultores", "protocol:9", 2)}, "08700.000002/2026-00": set()}
        (impact,) = suggestion_impacts(cases, load_dictionaries_from_text(CONSULTANCIES), read_text=None, suggestions=[suggestion()], analyze=analyze,
                                       already_found=lambda case: already_found[case.formatted_number]).values()
        self.assertEqual((impact.participations, impact.cases), (1, 1))
        self.assertEqual(analyzed, ["08700.000001/2026-00", "08700.000002/2026-00"])


def load_dictionaries_from_text(text: str):
    with tempfile.TemporaryDirectory() as directory:
        (Path(directory) / "consultorias_economicas.csv").write_bytes(text.encode("utf-8"))
        return load_dictionaries(Path(directory))


class OriginTests(SuggestionFileTestCase):
    def test_a_version_marks_the_terms_an_accepted_suggestion_brought_as_coming_from_the_ai_with_its_evidence(self) -> None:
        with closing(open_database(self.dict_dir / "cade.sqlite3")) as connection:
            ensure_dictionary_tables(connection)
            version_dictionary(connection, self.dict_dir, author="ana", message="inicial")
            append_suggestions(self.dict_dir, [suggestion()])
            self.decide("aceitar")
            apply_decisions(self.dict_dir)
            version_dictionary(connection, self.dict_dir, author="ana", message="sugestões aceitas")
            (change,) = changes_of_version(connection, 2)
        self.assertEqual((change["value"], change["origin"]), ("LCA Consultoria", "ia"))
        self.assertIn("1000", change["evidence"])


if __name__ == "__main__":
    unittest.main()
