"""Facts the code already knows about a case and hands to a question as closed options: its parties, by case."""

import sqlite3
from collections import defaultdict


def party_names_by_case(connection: sqlite3.Connection) -> dict[int, tuple[str, ...]]:
    names: dict[int, list[str]] = defaultdict(list)
    for case_id, name in connection.execute("SELECT case_id, name FROM case_timeline_parties ORDER BY case_id, name"):
        names[case_id].append(name)
    return {case_id: tuple(dict.fromkeys(found)) for case_id, found in names.items()}
