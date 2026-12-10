import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from cade_case_store.database import initialize_schema, open_database
from case_timeline_builder.extraction.parties.parties import party_key
from case_timeline_builder.storage.timeline_tables import TIMELINE_SCHEMA_VERSION, ensure_timeline_tables


class PartyKeyTests(unittest.TestCase):
    def test_spellings_of_the_same_company_share_a_key(self) -> None:
        # Real spellings from AC 08700.000726/2021-08 and its documents.
        for spellings in (("TIM S A", "TIM S.A.", "Tim S.A"), ("Oi S.A", "OI S/A", "Oi"), ("Telefônica Brasil SA", "TELEFONICA BRASIL S.A.")):
            with self.subTest(spellings=spellings):
                self.assertEqual(len({party_key(name) for name in spellings}), 1)

    def test_a_different_legal_entity_keeps_a_different_key(self) -> None:
        # A football SAF is not the association it came from; Ltda and S.A. are dropped, SAF is not.
        self.assertNotEqual(party_key("S.A.F. Botafogo"), party_key("Botafogo"))
        self.assertNotEqual(party_key("Claro S.A."), party_key("Claro Participações S.A."))

    def test_the_key_is_readable(self) -> None:
        self.assertEqual(party_key("Ifood.com Agência de Restaurantes Online S. A."), "ifood com agencia de restaurantes online")


class PartyKeyMigrationTests(unittest.TestCase):
    def test_a_version_12_base_gains_the_party_key_and_the_text_extractor_and_keeps_its_rows(self) -> None:
        with tempfile.TemporaryDirectory() as directory, closing(open_database(Path(directory) / "cade.sqlite3")) as connection:
            initialize_schema(connection)
            ensure_timeline_tables(connection)
            connection.execute("INSERT INTO cases (case_id, formatted_number, normalized_number, public_url, first_seen_at, updated_at) VALUES (1, 'x', 'x', '', '', '')")
            connection.execute("INSERT INTO case_timeline_parties (case_id, name, origin, role, role_basis) VALUES (1, 'TIM S A', 'interessado', '', '')")
            for (view,) in connection.execute("SELECT name FROM sqlite_master WHERE type = 'view'").fetchall():
                connection.execute(f'DROP VIEW "{view}"')
            connection.execute("DROP INDEX idx_case_timeline_parties_key")
            connection.execute("ALTER TABLE case_timeline_parties DROP COLUMN name_key")
            connection.execute("ALTER TABLE case_timeline_documents DROP COLUMN text_extractor")
            connection.execute("UPDATE case_timeline_meta SET value = '12' WHERE key = 'schema_version'")
            ensure_timeline_tables(connection)
            row = connection.execute("SELECT name, name_key FROM case_timeline_parties").fetchone()
            document_columns = {r[1] for r in connection.execute("PRAGMA table_info(case_timeline_documents)")}
            version = connection.execute("SELECT value FROM case_timeline_meta WHERE key = 'schema_version'").fetchone()[0]
        # The key of an old row is filled by the next build, never guessed by the migration.
        self.assertEqual((tuple(row), version), (("TIM S A", ""), str(TIMELINE_SCHEMA_VERSION)))
        self.assertIn("text_extractor", document_columns)


if __name__ == "__main__":
    unittest.main()
