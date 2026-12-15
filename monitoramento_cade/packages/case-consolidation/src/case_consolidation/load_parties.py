"""``parte``: the parties of each process, with a spelling-independent key and the root of the CNPJ when the text ties one to them.

The key (from the builder) is what lets a dashboard find "the same company" in several processes; it never merges two names that differ
in a word, so a company spelled two different ways in two processes stays two keys until a person says otherwise.
"""

import sqlite3

_PARTIES_SQL = """
INSERT INTO consolidado.parte (id_sei_process, party_name, party_key, origin, role, cnpj_root)
SELECT c.formatted_number, p.name, p.name_key, p.origin, p.role, COALESCE(k.cnpj_root, '')
FROM case_timeline_parties p
JOIN cases c ON c.case_id = p.case_id
JOIN consolidado.processo pr ON pr.id_sei_process = c.formatted_number
LEFT JOIN case_timeline_party_companies k ON k.case_id = p.case_id AND k.party_name = p.name
"""


def load_parties(source: sqlite3.Connection) -> None:
    source.execute(_PARTIES_SQL)
