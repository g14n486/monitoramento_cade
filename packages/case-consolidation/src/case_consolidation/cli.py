"""Command line: ``build`` writes the consolidated base next to the processing base; ``publish`` writes the dashboard's file from it."""

import argparse
import json
import sys
from contextlib import closing
from pathlib import Path

from cade_case_store.database import open_database
from run_toolkit.config import load_config
from run_toolkit.exceptions import CadeError

from case_consolidation.consolidated_build import write_consolidated
from case_consolidation.publication.archive import write_archive
from case_consolidation.publication.settings import archive_path

PROCESSING_FILE = "cade.sqlite3"
CONSOLIDATED_FILE = "consolidado.sqlite3"
ARCHIVE_FOLDER = "consolidados_anteriores"  # one copy of every replaced base, to compare methods (about 1 MB each)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="case-consolidation", description="Gera o consolidado.sqlite3 (fichas de documento e de caso) a partir da base de processamento"
                                     " e publica o arquivo do painel")
    parser.add_argument("--config", type=Path, default=Path("config.toml"))
    parser.add_argument("command", choices=("build", "publish"))
    args = parser.parse_args(argv)
    try:
        config = load_config(args.config)
        report = _build(config) if args.command == "build" else _publish(args.config, config)
    except (CadeError, OSError, ValueError) as exc:
        print(json.dumps({"erro": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def _build(config) -> dict:
    with closing(open_database(config.paths.data / PROCESSING_FILE)) as source:
        summary = write_consolidated(source, config.paths.data / CONSOLIDATED_FILE, archive=config.paths.data / ARCHIVE_FOLDER)
    return {"arquivo": str(config.paths.data / CONSOLIDATED_FILE), "casos": summary.cases, "processos": summary.processes,
            "fichas_de_documento": summary.document_fichas, "evidencias": summary.evidence, "execucoes": summary.executions,
            "propostas_ia": summary.proposals, "conferencias": summary.readings, "alertas_de_auditoria": summary.audit_flags}


def _publish(config_file: Path, config) -> dict:
    target = archive_path(config_file, config)
    summary = write_archive(config.paths.data / CONSOLIDATED_FILE, target)
    return {"arquivo": str(target), "casos": summary.cases, "entradas_do_relatorio": summary.report_entries, "bytes": summary.size_bytes,
            "dossies_gravados": summary.dossiers_written, "dossies_removidos": summary.dossiers_removed}


if __name__ == "__main__":
    sys.exit(main())
