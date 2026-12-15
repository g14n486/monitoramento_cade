"""Reading the processing base: what every loader needs to know about it."""

import sqlite3

# The build that produced a case's rows (all its entries share one); a case with no entries yet takes the last finished build.
CASE_BUILD_SQL = """COALESCE((SELECT MIN(en.build_id) FROM case_timeline_entries en WHERE en.case_id = {case_id}),
                             (SELECT build_id FROM case_timeline_builds WHERE finished_at <> '' ORDER BY finished_at DESC LIMIT 1), '')"""


def table_exists(connection: sqlite3.Connection, name: str) -> bool:
    return connection.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)).fetchone() is not None
