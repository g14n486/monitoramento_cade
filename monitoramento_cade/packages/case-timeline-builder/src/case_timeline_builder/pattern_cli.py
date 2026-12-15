"""The ``patterns`` command: measure the reading hypotheses on the fixed split of cases. Reads the base only, never writes it."""

import argparse
from contextlib import closing
from pathlib import Path

from run_toolkit.config import AppConfig
from case_timeline_builder.domain.dictionaries import load_dictionaries
from case_timeline_builder.storage.read_only_base import open_read_only
from case_timeline_builder.pattern_validation.report import validation_report
from case_timeline_builder.pattern_validation.split import read_split
from case_timeline_builder.extraction.text_store import text_store_of

DEFAULT_SPLIT_FILE = Path("validacao/padroes/divisao.csv")
_TABLES_READ = ("cases", "case_protocols", "case_timeline_documents", "case_timeline_participations")


def add_pattern_command(commands: argparse._SubParsersAction) -> argparse.ArgumentParser:
    patterns = commands.add_parser("patterns", help="Validar padrões de leitura nos processos de teste (só lê a base)")
    patterns.add_argument("--divisao", type=Path, default=None, help=f"CSV da divisão desenvolvimento/teste (padrão: {DEFAULT_SPLIT_FILE}, ao lado do config)")
    return patterns


def run_pattern_command(args: argparse.Namespace, config: AppConfig) -> dict[str, object]:
    split_file = args.divisao or args.config.resolve().parent / DEFAULT_SPLIT_FILE
    with closing(open_read_only(config.paths.data / "cade.sqlite3", _TABLES_READ)) as connection:
        return validation_report(connection, read_split(split_file), split_file, load_dictionaries(config.paths.dict_dir), config.paths.data,
                                 text_store_of(config.paths))
