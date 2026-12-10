"""The reference tables the dashboard views join: sectors by CNAE division and legal deadlines with their legal basis."""

import sqlite3

from cade_case_store.database import database_transaction
from case_timeline_builder.domain.dictionaries import Dictionaries


def write_reference_tables(connection: sqlite3.Connection, dictionaries: Dictionaries) -> None:
    """Replace both tables with what the dictionaries say now; nothing points at them, so a stale row can simply go."""
    with database_transaction(connection):
        connection.execute("DELETE FROM case_timeline_cnae_sections")
        connection.executemany("INSERT INTO case_timeline_cnae_sections (section, name, division_from, division_to) VALUES (?,?,?,?)",
                               [(s.section, s.name, s.division_from, s.division_to) for s in dictionaries.sectors])
        connection.execute("DELETE FROM case_timeline_legal_deadlines")
        connection.executemany("INSERT INTO case_timeline_legal_deadlines (key, days, legal_basis) VALUES (?,?,?)",
                               [(d.key, d.days, d.legal_basis) for d in dictionaries.legal_deadlines])
