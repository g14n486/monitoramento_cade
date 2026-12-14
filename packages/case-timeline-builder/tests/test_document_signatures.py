import sqlite3
import unittest
from contextlib import closing

from case_timeline_builder.analysis.case_analysis import analyze_case
from case_timeline_builder.domain.author_roles import ATTORNEYS_OFFICE, SUPERINTENDENCE, TRIBUNAL
from case_timeline_builder.domain.dictionaries import Dictionaries
from case_timeline_builder.domain.signatures import document_signatures
from case_timeline_builder.storage.extraction_storage import replace_case_results
from case_timeline_builder.storage.timeline_tables import TIMELINE_SCHEMA_VERSION, ensure_timeline_tables
from case_timeline_extraction_helpers import AC_ORDINARIO_LABEL, case_with

# Real shapes of the movement (case 08700.000726/2021-08 and others): the unit of the movement is the unit that signed.
TECHNICAL_NOTE = (("Nota Técnica 51", "2021-05-03"),)
SIGNED_BY_COORDINATION_THEN_SG = (
    ("Assinado Documento 1000 (Nota Técnica 51) por servidor.cgaa", "2021-05-03T10:00:00", "CGAA11"),
    ("Assinado Documento 1000 (Nota Técnica 51) por superintendente.sg", "2021-05-04T18:30:00", "SG"),
)


def _stored(case, read_text) -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("CREATE TABLE cases (case_id INTEGER PRIMARY KEY, formatted_number TEXT, normalized_number TEXT)")
    connection.execute("INSERT INTO cases VALUES (?, ?, ?)", (case.case_id, case.formatted_number, case.normalized_number))
    ensure_timeline_tables(connection)
    connection.execute("INSERT INTO case_timeline_builds (build_id, started_at, logic_hash, logic_version) VALUES ('b', 'now', 'h', '1')")
    replace_case_results(connection, "b", case.case_id, analyze_case(case, Dictionaries(), read_text))
    return connection


class SignatureReadingTests(unittest.TestCase):
    def test_each_signature_movement_becomes_one_signature_in_the_order_signed(self) -> None:
        case, _ = case_with(TECHNICAL_NOTE, movements=SIGNED_BY_COORDINATION_THEN_SG)
        signatures = document_signatures(case.movements)
        self.assertEqual([(s.sei_document_id, s.position, s.unit, s.signer, s.role, s.signed_at) for s in signatures], [
            ("1000", 1, "CGAA11", "servidor.cgaa", SUPERINTENDENCE, "2021-05-03T10:00:00"),
            ("1000", 2, "SG", "superintendente.sg", SUPERINTENDENCE, "2021-05-04T18:30:00"),
        ])

    def test_a_signature_movement_without_the_document_type_is_read_too(self) -> None:
        """Real shape in 08700.004455/2016-94: "Assinado Documento 0971305 por login"; leading zeros are kept."""
        case, _ = case_with(TECHNICAL_NOTE, movements=(("Assinado Documento 0971305 por servidor.pfe", "2021-10-01T10:00:00", "PFE-CADE"),))
        self.assertEqual([(s.sei_document_id, s.signer) for s in document_signatures(case.movements)], [("0971305", "servidor.pfe")])

    def test_other_movements_are_not_signatures(self) -> None:
        case, _ = case_with(TECHNICAL_NOTE, movements=(("Disponibilizado acesso externo para Fulano", "2021-05-03T10:00:00", "PROT"),
                                                       ("Cancelada assinatura do Documento 1000", "2021-05-03T11:00:00", "CGAA11")))
        self.assertEqual(document_signatures(case.movements), ())


class StoredSignatureTests(unittest.TestCase):
    def test_the_drafting_unit_is_the_first_signer_and_the_approving_unit_the_last(self) -> None:
        """A Nota Técnica registered and signed by a coordination, then signed by the Superintendent, is the SG's position."""
        case, read_text = case_with(TECHNICAL_NOTE, movements=SIGNED_BY_COORDINATION_THEN_SG, type_label=AC_ORDINARIO_LABEL)
        with closing(_stored(case, read_text)) as connection:
            rows = connection.execute("SELECT sei_document_id, signatures, drafting_unit, drafting_role, approving_unit, approving_role"
                                      " FROM v_case_timeline_document_authorship").fetchall()
        self.assertEqual(rows, [("1000", 2, "CGAA11", SUPERINTENDENCE, "SG", SUPERINTENDENCE)])

    def test_a_rebuild_replaces_the_signatures_of_the_case(self) -> None:
        case, read_text = case_with(TECHNICAL_NOTE, movements=SIGNED_BY_COORDINATION_THEN_SG, type_label=AC_ORDINARIO_LABEL)
        with closing(_stored(case, read_text)) as connection:
            replace_case_results(connection, "b", case.case_id, analyze_case(case, Dictionaries(), read_text))
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM case_timeline_document_signatures").fetchone()[0], 2)

    def test_a_version_14_base_gains_the_table_and_moves_to_the_current_version(self) -> None:
        connection = sqlite3.connect(":memory:")
        connection.execute("CREATE TABLE cases (case_id INTEGER PRIMARY KEY, formatted_number TEXT, normalized_number TEXT)")
        ensure_timeline_tables(connection)
        connection.execute("DROP VIEW v_case_timeline_document_authorship")
        connection.execute("DROP TABLE case_timeline_document_signatures")
        connection.execute("UPDATE case_timeline_meta SET value = '14' WHERE key = 'schema_version'")
        ensure_timeline_tables(connection)
        tables = {r[0] for r in connection.execute("SELECT name FROM sqlite_master")}
        self.assertTrue({"case_timeline_document_signatures", "v_case_timeline_document_authorship"} <= tables)
        self.assertEqual(connection.execute("SELECT value FROM case_timeline_meta WHERE key = 'schema_version'").fetchone()[0], str(TIMELINE_SCHEMA_VERSION))

    def test_the_migrated_summary_accepts_a_tcc_request(self) -> None:
        """Version 15 names the class of a requerimento de TCC; the summary of a version 14 base had a CHECK without it."""
        connection = sqlite3.connect(":memory:")
        connection.execute("CREATE TABLE cases (case_id INTEGER PRIMARY KEY, formatted_number TEXT, normalized_number TEXT)")
        connection.execute("INSERT INTO cases VALUES (1, 'x', 'y')")
        ensure_timeline_tables(connection)
        connection.execute("DROP TABLE case_timeline_case_summary")
        connection.execute("CREATE TABLE case_timeline_case_summary (case_id INTEGER PRIMARY KEY, case_class TEXT CHECK (case_class IN ('AC')))")
        connection.execute("UPDATE case_timeline_meta SET value = '14' WHERE key = 'schema_version'")
        ensure_timeline_tables(connection)
        ddl = connection.execute("SELECT sql FROM sqlite_master WHERE name = 'case_timeline_case_summary'").fetchone()[0]
        self.assertIn("'TCC'", ddl)


class SigningUnitRoleTests(unittest.TestCase):
    def test_units_that_sign_decisions_have_a_role(self) -> None:
        from case_timeline_builder.domain.author_roles import author_role
        expected = {"PRES": TRIBUNAL, "CGP": TRIBUNAL, "SGA1": SUPERINTENDENCE, "SGA2": SUPERINTENDENCE, "PRO-SG": SUPERINTENDENCE,
                    "CGCJ": ATTORNEYS_OFFICE, "ASSTEC-CGCJ": ATTORNEYS_OFFICE, "CGEP": ATTORNEYS_OFFICE, "CGMA": ATTORNEYS_OFFICE}
        self.assertEqual({unit: author_role(unit) for unit in expected}, expected)


if __name__ == "__main__":
    unittest.main()
