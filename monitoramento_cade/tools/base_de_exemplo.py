"""Write a small consolidated base, with the screen tables (tela_*), from the seed of the consolidation tests.

Usage: uv run python tools/base_de_exemplo.py OUTPUT.sqlite3

tools/check.sh runs the dashboard's tests over it (CONSOLIDADO=OUTPUT), so the tests that need a real base never skip
and a screen table the dashboard's fixture does not know fails the check. Two processes, no personal data.
"""

import sys
import tempfile
from contextlib import closing
from pathlib import Path

TESTS = Path(__file__).resolve().parents[1] / "packages/case-consolidation/tests"
sys.path.insert(0, str(TESTS))

from cade_case_store.database import open_database  # noqa: E402
from case_consolidation.consolidated_build import write_consolidated  # noqa: E402
from test_consolidation import seed_processing_database  # noqa: E402
from test_screen import EXTERNAL_ACCESS  # noqa: E402
from test_painel import MOVEMENTS  # noqa: E402


def write_example_base(target: Path) -> None:
    with tempfile.TemporaryDirectory() as directory, closing(open_database(Path(directory) / "cade.sqlite3")) as source:
        seed_processing_database(source)
        for statement in (*MOVEMENTS, EXTERNAL_ACCESS):
            source.execute(*statement)
        source.commit()
        write_consolidated(source, target)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    write_example_base(Path(sys.argv[1]))
