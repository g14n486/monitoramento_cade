"""Command line: ``build`` writes the consolidated base next to the processing base."""

import argparse
import json
import sys
from contextlib import closing
from pathlib import Path

from cade_case_store.database import open_database
from run_toolkit.config import load_config
from run_toolkit.exceptions import CadeError

from case_consolidation.consolidated_build import write_consolidated

PROCESSING_FILE = "cade.sqlite3"
CONSOLIDATED_FILE = "consolidado.sqlite3"
ARCHIVE_FOLDER = "consolidados_anteriores"  # one copy of every replaced base, to compare methods (about 1 MB each)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="case-consolidation", description="Gera o consolidado.sqlite3 (fichas de documento e de caso) a partir da base de processamento")
    parser.add_argument("--config", type=Path, default=Path("config.toml"))
    parser.add_argument("command", choices=("build",))
    args = parser.parse_args(argv)
    try:
        config = load_config(args.config)
        with closing(open_database(config.paths.data / PROCESSING_FILE)) as source:
            summary = write_consolidated(source, config.paths.data / CONSOLIDATED_FILE, archive=config.paths.data / ARCHIVE_FOLDER)
    except (CadeError, OSError, ValueError) as exc:
        print(json.dumps({"erro": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps({"arquivo": str(config.paths.data / CONSOLIDATED_FILE), "casos": summary.cases, "processos": summary.processes,
                      "fichas_de_documento": summary.document_fichas, "evidencias": summary.evidence, "execucoes": summary.executions,
                      "propostas_ia": summary.proposals, "conferencias": summary.readings, "alertas_de_auditoria": summary.audit_flags}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
