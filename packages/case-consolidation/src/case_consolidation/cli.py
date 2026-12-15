"""Command line: ``build`` writes the consolidated base, with the screen tables the dashboard reads, where ``[consolidacao]`` says."""

import argparse
import json
import sys
from contextlib import closing
from pathlib import Path

from cade_case_store.database import open_database
from run_toolkit.config import load_config
from run_toolkit.exceptions import CadeError

from case_consolidation.consolidated_build import write_consolidated
from case_consolidation.settings import consolidation_paths

PROCESSING_FILE = "cade.sqlite3"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="case-consolidation", description="Gera o consolidado.sqlite3 (fichas de documento e de caso e as tabelas tela_* do painel)"
                                     " a partir da base de processamento")
    parser.add_argument("--config", type=Path, default=Path("config.toml"))
    parser.add_argument("command", choices=("build",))
    args = parser.parse_args(argv)
    try:
        report = _build(args.config)
    except (CadeError, OSError, ValueError) as exc:
        print(json.dumps({"erro": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def _build(config_file: Path) -> dict:
    config = load_config(config_file)
    paths = consolidation_paths(config_file, config)
    with closing(open_database(config.paths.data / PROCESSING_FILE)) as source:
        summary = write_consolidated(source, paths.base, snapshots=paths.snapshots)
    return {"arquivo": str(paths.base), "casos": summary.cases, "processos": summary.processes,
            "fichas_de_documento": summary.document_fichas, "evidencias": summary.evidence, "execucoes": summary.executions,
            "propostas_ia": summary.proposals, "conferencias": summary.readings, "alertas_de_auditoria": summary.audit_flags,
            "entradas_do_relatorio_da_tela": summary.screen_report_entries}


if __name__ == "__main__":
    sys.exit(main())
