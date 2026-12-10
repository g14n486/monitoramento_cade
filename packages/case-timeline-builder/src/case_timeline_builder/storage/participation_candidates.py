"""The parties a mention may be about, when it names several and proves none (party_basis ``candidatas``): one row per party."""

import sqlite3

PARTICIPATION_CANDIDATES_DDL = """
CREATE TABLE IF NOT EXISTS case_timeline_participation_candidates (
    participation_id INTEGER NOT NULL REFERENCES case_timeline_participations(participation_id) ON DELETE CASCADE,
    case_id INTEGER NOT NULL,
    party_name TEXT NOT NULL,
    party_basis TEXT NOT NULL,
    PRIMARY KEY (participation_id, party_name),
    FOREIGN KEY (case_id, party_name) REFERENCES case_timeline_parties(case_id, name) ON DELETE CASCADE
) STRICT;
CREATE INDEX IF NOT EXISTS idx_case_timeline_participation_candidates_party ON case_timeline_participation_candidates(case_id, party_name);
"""


def insert_candidates(connection: sqlite3.Connection, participation_id: int, case_id: int, candidates: tuple[tuple[str, str], ...]) -> None:
    connection.executemany("INSERT INTO case_timeline_participation_candidates VALUES (?, ?, ?, ?)",
                           [(participation_id, case_id, name, basis) for name, basis in candidates])
