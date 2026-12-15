"""The fixed split of cases into development (seen while writing a rule) and test (never inspected).

The file lists the development cases, each with why and when it was seen; a case it does not list is an unseen test case.
A test case that is inspected to understand a failure moves to development, in a commit: the split only grows that way.
"""

import csv
import hashlib
from dataclasses import dataclass
from pathlib import Path

DEVELOPMENT, TEST = "desenvolvimento", "teste"
SPLITS = (DEVELOPMENT, TEST)
COLUMNS = ("processo", "conjunto", "motivo", "data")


class SplitError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class CaseSplit:
    sets_by_case: dict[str, str]
    sha256: str

    def of(self, case_number: str) -> str:
        return self.sets_by_case.get(case_number, TEST)


def read_split(path: Path) -> CaseSplit:
    raw = path.read_bytes()
    rows = list(csv.DictReader(raw.decode("utf-8").splitlines()))
    if rows and tuple(rows[0]) != COLUMNS:
        raise SplitError(f"{path}: colunas esperadas {', '.join(COLUMNS)}")
    for row in rows:
        if row["conjunto"] not in SPLITS:
            raise SplitError(f"{path}: conjunto {row['conjunto']!r} de {row['processo']} não é {' nem '.join(SPLITS)}")
    return CaseSplit({row["processo"]: row["conjunto"] for row in rows}, hashlib.sha256(raw).hexdigest())
