import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from cade_case_store.database import initialize_schema, open_database
from case_timeline_builder.domain.author_roles import (ADMINISTRATIVE_SUPPORT, ATTORNEYS_OFFICE, AUTHOR_ROLES, ECONOMIC_STUDIES, EXTERNAL, OTHER_BODY,
                                                       SUPERINTENDENCE, TRIBUNAL, UNKNOWN, author_role)
from case_timeline_builder.storage.timeline_tables import TIMELINE_SCHEMA_VERSION, ensure_timeline_tables

# Units seen in the real database (code -> expected role).
REAL_UNITS = {
    "PROT": EXTERNAL, "DIAP": ADMINISTRATIVE_SUPPORT, "SEI": ADMINISTRATIVE_SUPPORT, "SECONT": ADMINISTRATIVE_SUPPORT,
    "CGAA1": SUPERINTENDENCE, "CGAA11": SUPERINTENDENCE, "UCD-SG": SUPERINTENDENCE, "UCD-CGAA4": SUPERINTENDENCE, "GAB-SG": SUPERINTENDENCE,
    "SG-TRIAGEM CONDUTAS": SUPERINTENDENCE,
    "GAB1": TRIBUNAL, "GAB6": TRIBUNAL, "GAB-PRES": TRIBUNAL, "Plenário": TRIBUNAL, "ASSTEC-PRES": TRIBUNAL, "UCD-PRES": TRIBUNAL,
    "PFE-CADE": ATTORNEYS_OFFICE, "UCD-PFE": ATTORNEYS_OFFICE, "DEE": ECONOMIC_STUDIES, "MPF": OTHER_BODY,
}


def _fresh_database(directory: str) -> sqlite3.Connection:
    connection = open_database(Path(directory) / "cade.sqlite3")
    initialize_schema(connection)
    ensure_timeline_tables(connection)
    connection.execute("INSERT INTO cases (case_id, normalized_number, formatted_number, public_url, first_seen_at, updated_at) VALUES (1, '08700000001202600', '08700.000001/2026-00', '', '', '')")
    return connection


class AuthorRoleTests(unittest.TestCase):
    def test_every_unit_seen_in_the_real_base_has_the_expected_role(self) -> None:
        for unit, role in REAL_UNITS.items():
            self.assertEqual(author_role(unit), role, unit)

    def test_an_empty_or_new_unit_is_unknown_and_never_guessed(self) -> None:
        self.assertEqual((author_role(""), author_role("XYZ-NOVA")), (UNKNOWN, UNKNOWN))

    def test_the_documents_table_accepts_only_the_vocabulary(self) -> None:
        with tempfile.TemporaryDirectory() as directory, closing(_fresh_database(directory)) as connection:
            for index, role in enumerate(AUTHOR_ROLES):
                connection.execute("INSERT INTO case_timeline_documents (case_id, source_ref, sei_document_id, document_kind, title, document_date, text_status, pages, author_role) VALUES (1, ?, 'd', 'k', 't', '2026-01-01', 'ok', 1, ?)", (f"p{index}", role))
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("INSERT INTO case_timeline_documents (case_id, source_ref, sei_document_id, document_kind, title, document_date, text_status, pages, author_role) VALUES (1, 'bad', 'd', 'k', 't', '2026-01-01', 'ok', 1, 'parte')")

    def test_a_version_9_base_gains_the_column_and_keeps_its_documents(self) -> None:
        with tempfile.TemporaryDirectory() as directory, closing(_fresh_database(directory)) as connection:
            connection.execute("INSERT INTO case_timeline_documents (case_id, source_ref, sei_document_id, document_kind, title, document_date, text_status, pages, author_role) VALUES (1, 'p1', 'd', 'k', 't', '2026-01-01', 'ok', 1, 'tribunal')")
            connection.execute("ALTER TABLE case_timeline_documents DROP COLUMN author_role")
            connection.execute("UPDATE case_timeline_meta SET value = '9' WHERE key = 'schema_version'")
            ensure_timeline_tables(connection)
            self.assertEqual([r[0] for r in connection.execute("SELECT author_role FROM case_timeline_documents")], ["desconhecido"])
            self.assertEqual(connection.execute("SELECT value FROM case_timeline_meta WHERE key = 'schema_version'").fetchone()[0], str(TIMELINE_SCHEMA_VERSION))


if __name__ == "__main__":
    unittest.main()
