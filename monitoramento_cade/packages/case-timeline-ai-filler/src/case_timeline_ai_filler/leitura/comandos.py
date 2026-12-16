"""The reading commands of the filler: ``plan-readings`` (free: what would be read, by level and family, and why the rest is not),
``export-readings`` (the packs, for ``case-timeline-ai-runner run``) and ``import-readings`` (the folders the runner wrote, into the base).

None of them calls a model or the network.
"""

import argparse
import sqlite3
import time
from pathlib import Path

from cade_case_store.database import acquire_database_lock
from case_timeline_ai_filler.leitura.escopo import ALL, STAGES
from case_timeline_ai_filler.leitura.exportacao import build_reading_batch
from case_timeline_ai_filler.leitura.importacao import import_readings
from case_timeline_ai_filler.packs.pack_files import write_jsonl
from case_timeline_builder.extraction.document_text import read_document_text
from case_timeline_builder.extraction.text_store import text_store_of
from run_toolkit.clock import utc_now_iso
from run_toolkit.config import AppConfig
from run_toolkit.json_output import emit_json
from run_toolkit.reading_settings import load_reading_settings

READING_COMMANDS = ("plan-readings", "export-readings", "import-readings")


def add_reading_commands(commands: argparse._SubParsersAction) -> None:
    plan = commands.add_parser("plan-readings", help="Sem custo: documentos que a leitura por documento leria, por nível e família, e por que os outros ficam de fora")
    export = commands.add_parser("export-readings", help="Gravar os pacotes de leitura por documento em JSONL (para case-timeline-ai-runner run)")
    importer = commands.add_parser("import-readings", help="Conferir e guardar na base as leituras que o runner gravou em <data>/leituras")
    for sub in (plan, export, importer):
        sub.add_argument("--config", type=Path, default=Path("config.toml"))
    for sub in (plan, export):
        sub.add_argument("case_number", nargs="?", help="Número do processo (padrão: todos)")
        sub.add_argument("--etapa", choices=STAGES, default=ALL, help="ancoras (peças obrigatórias por lei, primeiro), restante (o resto, com o escopo que elas permitem) ou todas")
    export.add_argument("--output", type=Path, required=True, help="Arquivo JSONL de saída")
    importer.add_argument("--leituras", type=Path, default=None, help="Pasta das leituras (padrão: <data>/[leitura].diretorio)")


def run_reading_command(connection: sqlite3.Connection, args: argparse.Namespace, number: str, config: AppConfig) -> int:
    settings = load_reading_settings(args.config)
    if args.command == "import-readings":
        root = args.leituras or settings.readings_root(config.paths.data)
        with acquire_database_lock(config.paths.data / ".cade.lock"):
            emit_json({"pasta": str(root), **import_readings(connection, root).as_dict()})
        return 0
    started_at, clock = utc_now_iso(), time.perf_counter()
    store = text_store_of(config.paths)
    batch = build_reading_batch(connection, lambda path, file_format, sha256: read_document_text(path, file_format, sha256, store), config.paths.data,
                                normalized_number=number, stage=args.etapa, justification=settings.justification, piece_chars=settings.piece_chars)
    record = {"etapa": args.etapa, "pedaco_caracteres": settings.piece_chars, "justificativa": settings.justification, **batch.summary()}
    if args.command == "export-readings":
        write_jsonl(args.output, batch.packs)
        record |= {"arquivo": str(args.output), "iniciado_em": started_at, "segundos": round(time.perf_counter() - clock, 1)}
    emit_json(record)
    return 0
