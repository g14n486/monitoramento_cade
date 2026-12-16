"""Command line: ``build`` writes the consolidated base, with the screen tables the dashboard reads, where ``[consolidacao]`` says;
``fichas`` writes one ``ficha.md`` per process from that base (``[consolidacao] fichas``)."""

import argparse
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from cade_case_store.database import open_database
from run_toolkit.config import load_config
from run_toolkit.clock import utc_now_iso
from run_toolkit.exceptions import CadeError
from run_toolkit.reading_settings import load_reading_settings

from case_consolidation.consolidated_build import ReadingInputs, write_consolidated
from case_consolidation.ficha_markdown import write_fichas
from case_consolidation.settings import consolidation_paths

PROCESSING_FILE = "cade.sqlite3"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="case-consolidation", description="Gera o consolidado.sqlite3 (fichas de documento e de caso e as tabelas tela_* do painel)"
                                     " a partir da base de processamento")
    parser.add_argument("--config", type=Path, default=Path("config.toml"))
    parser.add_argument("command", choices=("build", "fichas"))
    args = parser.parse_args(argv)
    try:
        report = _build(args.config) if args.command == "build" else _fichas(args.config)
    except (CadeError, OSError, ValueError, sqlite3.Error) as exc:
        print(json.dumps({"erro": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def _build(config_file: Path) -> dict:
    config = load_config(config_file)
    paths = consolidation_paths(config_file, config)
    with closing(open_database(config.paths.data / PROCESSING_FILE)) as source:
        inputs = ReadingInputs(load_reading_settings(config_file), config.paths.dict_dir / "correcoes.csv", paths.fichas)
        summary = write_consolidated(source, paths.base, snapshots=paths.snapshots, readings=inputs)
    return {"arquivo": str(paths.base), "casos": summary.cases, "processos": summary.processes,
            "fichas_de_documento": summary.document_fichas, "evidencias": summary.evidence, "execucoes": summary.executions,
            "propostas_ia": summary.proposals, "conferencias": summary.readings, "alertas_de_auditoria": summary.audit_flags,
            "leituras_por_documento": summary.document_readings, "fichas_de_processo": summary.process_fichas,
            "entradas_do_relatorio_da_tela": summary.screen_report_entries}


def _fichas(config_file: Path) -> dict:
    config = load_config(config_file)
    paths = consolidation_paths(config_file, config)
    if not paths.base.is_file():
        raise CadeError(f"Base consolidada ausente em {paths.base}: rode 'case-consolidation build' antes.")
    with closing(sqlite3.connect(f"file:{paths.base}?mode=ro", uri=True)) as consolidated:
        written = write_fichas(consolidated, paths.fichas, utc_now_iso())
    return {"pasta": str(paths.fichas), "fichas": written}


if __name__ == "__main__":
    sys.exit(main())
