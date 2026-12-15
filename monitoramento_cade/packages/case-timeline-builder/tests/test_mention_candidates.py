"""A mention without a proven owner is one row, with the parties it may be about listed beside it, not one row per party."""

import tempfile
import unittest
from pathlib import Path

from cade_case_store.case_repository import CaseRepository
from cade_case_store.database import initialize_schema, open_database
from cade_case_store.models import DiscoveredCase

from case_timeline_extraction_helpers import FFU, SPORTS, analyze
from case_timeline_builder.domain.dictionaries import KIND_ECONOMIC_CONSULTANCY, Dictionaries, Entity
from case_timeline_builder.extraction.third_parties.participations import CANDIDATES
from case_timeline_builder.storage.entry_storage import start_build
from case_timeline_builder.storage.extraction_storage import replace_case_results, write_entities
from case_timeline_builder.storage.timeline_tables import ensure_timeline_tables

PONTUAL = Entity("Eduardo Pontual Ribeiro", KIND_ECONOMIC_CONSULTANCY, ("Eduardo Pontual",))
DICTIONARIES = Dictionaries(entities=(PONTUAL,))
# A citation (not authorship) in a paragraph that names both parties.
CITATION = "Como assentou o Conselheiro Eduardo Pontual, a Futebol Forte União e a Sports Media Entertainment S.A. atuam no mesmo mercado."


def mentions(analysis):
    return [p for p in analysis.participations if p.relation == "mencao" and p.source_kind == "texto_do_documento"]


class MentionCandidateTests(unittest.TestCase):
    def test_a_mention_near_two_parties_is_one_row_with_both_as_candidates(self) -> None:
        (row,) = mentions(analyze((("Parecer", "2026-05-01"),), [[CITATION]], dictionaries=DICTIONARIES))
        self.assertEqual((row.party_name, row.party_basis), (None, CANDIDATES))
        self.assertEqual({name for name, _ in row.candidates}, {FFU, SPORTS})

    def test_two_occurrences_on_a_page_near_different_parties_keep_every_candidate(self) -> None:
        third = "Clube Exemplo S.A."
        text = CITATION + "\n\nComo assentou o Conselheiro Eduardo Pontual, a Sports Media Entertainment S.A. e o Clube Exemplo S.A. concorrem."
        (row,) = mentions(analyze((("Parecer", "2026-05-01"),), [[text]], dictionaries=DICTIONARIES, parties=(FFU, SPORTS, third)))
        self.assertEqual({name for name, _ in row.candidates}, {FFU, SPORTS, third})

    def test_a_mention_near_one_party_keeps_that_party(self) -> None:
        text = "Como assentou o Conselheiro Eduardo Pontual, a Futebol Forte União atua no mercado."
        (row,) = mentions(analyze((("Parecer", "2026-05-01"),), [[text]], dictionaries=DICTIONARIES))
        self.assertEqual((row.party_name, row.candidates), (FFU, ()))

    def test_the_candidates_are_stored_beside_the_mention_and_go_with_it_on_a_rebuild(self) -> None:
        analysis = analyze((("Parecer", "2026-05-01"),), [[CITATION]], dictionaries=DICTIONARIES)
        connection = open_database(Path(tempfile.mkdtemp()) / "cade.sqlite3")
        self.addCleanup(connection.close)
        initialize_schema(connection)
        ensure_timeline_tables(connection)
        CaseRepository(connection).upsert_discovered_cases([DiscoveredCase("08700000001202600", "08700.000001/2026-00", "")])
        write_entities(connection, DICTIONARIES)
        start_build(connection, "b1", "hash", "1")
        replace_case_results(connection, "b1", 1, analysis)
        stored = connection.execute("SELECT p.party_name, p.party_basis, group_concat(c.party_name, '|') FROM case_timeline_participations p"
                                    " JOIN case_timeline_participation_candidates c USING (participation_id) WHERE p.relation = 'mencao'"
                                    " GROUP BY p.participation_id").fetchall()
        self.assertEqual([(party, basis, set(names.split("|"))) for party, basis, names in stored], [(None, CANDIDATES, {FFU, SPORTS})])
        start_build(connection, "b2", "hash", "1")
        replace_case_results(connection, "b2", 1, analysis)
        self.assertEqual(connection.execute("SELECT count(*) FROM case_timeline_participation_candidates").fetchone()[0], 2)


if __name__ == "__main__":
    unittest.main()
