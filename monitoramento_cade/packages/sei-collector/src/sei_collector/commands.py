"""Command execution bootstrap for sei-collector."""

import json
import logging
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from typing import TextIO
from urllib.parse import urlencode, urljoin

from cade_case_store.case_repository import CaseRepository
from sei_collector.settings import CollectorConfig, load_collector_config
from cade_case_store.database import acquire_database_lock, checkpoint_database, initialize_schema, open_database
from run_toolkit.exceptions import CadeError
from cade_case_store.identifiers import normalize_process_number
from sei_collector.collection.progress import ProgressReporter
from run_toolkit.run_logger import open_run_log
from cade_case_store.run_repository import RunRepository
from sei_collector.collection.case_reparse import reparse_cached_cases
from sei_collector.cli import CliCommand
from sei_collector.collection.collector import SeiCollector
from sei_collector.collection.document_scope import DocumentScope
from sei_collector.collection.document_storage import SeiDocumentStore
from sei_collector.portal.http_client import SeiHttpClient
from sei_collector.portal.page_cache import SeiPageCache

LOG = logging.getLogger(__name__)
SOURCE_NAME = SeiHttpClient.SOURCE_NAME


def emit_json(payload: dict[str, object], stream: TextIO | None = None) -> None:
    print(json.dumps(payload, ensure_ascii=False), file=stream or sys.stdout, flush=True)


def execute_cli_command(command: CliCommand) -> int:
    """Load config, open the unified database, and execute the requested CLI command."""
    try:
        config = load_collector_config(command.config_path)
        db_path = config.paths.data / "cade.sqlite3"
        with closing(open_database(db_path)) as connection:
            initialize_schema(connection)
            if command.command == "cases":
                return _execute_cases_query(connection, config, command)
            with acquire_database_lock(config.paths.data / ".cade.lock"):
                if command.command == "reparse":
                    return _execute_reparse(connection, config, command)
                if command.command == "resume-source":
                    RunRepository(connection).resume_source(SOURCE_NAME)
                    emit_json({"fonte": SOURCE_NAME, "suspensa": False})
                    return 0
                return _execute_collection_run(connection, config, command, db_path)
    except (CadeError, OSError, ValueError, sqlite3.Error) as exc:
        emit_json({"erro": str(exc)}, sys.stderr)
        return 1


def _execute_cases_query(connection: sqlite3.Connection, config: CollectorConfig, command: CliCommand) -> int:
    case_type = config.sei.case_types.get(command.case_type or "", command.case_type or "")
    cases = CaseRepository(connection).query_cases(
        interested=command.interested,
        case_type=case_type,
        start_date=command.start_date.isoformat() if command.start_date else "",
        end_date=command.end_date.isoformat() if command.end_date else "",
        unit=command.unit,
    )
    for item in cases:
        emit_json(item.to_dict())
    return 0


def _execute_reparse(connection: sqlite3.Connection, config: CollectorConfig, command: CliCommand) -> int:
    case_number = normalize_process_number(command.case_number) if command.case_number else ""
    summary = reparse_cached_cases(CaseRepository(connection), SeiPageCache(config.paths.cache), case_number)
    checkpoint_database(connection)
    emit_json(summary.to_dict())
    return 1 if summary.cases_failed else 0


def _scope_key(command: CliCommand) -> str:
    return json.dumps(
        {
            "command": command.command,
            "case": command.case_number,
            "start": command.start_date.isoformat() if command.start_date else None,
            "end": command.end_date.isoformat() if command.end_date else None,
            "type": command.case_type,
            "pending": command.pending,
            "all_documents": command.all_documents,
        },
        sort_keys=True,
    )


def _document_scope(config: CollectorConfig, command: CliCommand) -> DocumentScope:
    if command.all_documents:
        return DocumentScope.everything()
    return DocumentScope(skipped_types=config.collection.skip_document_types)


def _execute_collection_run(
    connection: sqlite3.Connection,
    config: CollectorConfig,
    command: CliCommand,
    db_path: Path,
) -> int:
    run_repo = RunRepository(connection)
    with open_run_log(config.paths.logs, SOURCE_NAME, command.command, command.run_id, config.logging.level) as log_path:
        run_id = run_repo.resume_or_create_run(
            source_name=SOURCE_NAME,
            command_name=command.command,
            scope_key=_scope_key(command),
            new_run_id=command.run_id,
            log_path=str(log_path),
            revisit=command.revisit,
        )
        LOG.info("Iniciando %s | run_id=%s | db=%s | cache=%s", command.command, run_id, db_path, config.paths.cache / SOURCE_NAME)
        print(f"[sei-collector] Log em tempo real: {log_path}", file=sys.stderr, flush=True)

        progress = ProgressReporter(stream=sys.stderr)
        collector = SeiCollector(
            config=config,
            search_url=urljoin(config.sei.base_url, config.sei.search_path) + "?" + urlencode(config.sei.search_params),
            http_client=SeiHttpClient(config.sei, run_repo, config.paths.cache, announce=progress.announce),
            case_repo=CaseRepository(connection),
            run_repo=run_repo,
            page_cache=SeiPageCache(config.paths.cache),
            document_store=SeiDocumentStore(config.paths.data),
            document_scope=_document_scope(config, command),
            progress=progress,
        )
        summary, paused_by_source = collector.run(
            run_id=run_id,
            command_name=command.command,
            download_documents=command.command == "collect",
            case_number=command.case_number,
            start_date=command.start_date,
            end_date=command.end_date,
            case_type=command.case_type,
            revisit=command.revisit,
            pending=command.pending,
        )
        final_status = summary.resolve_status(paused_by_source=paused_by_source)
        run_repo.finish_run(run_id, final_status, summary.counters())
        checkpoint_database(connection)
        for line in summary.format_report_lines(final_status, log_path=log_path):
            LOG.info(line)
            print(line, file=sys.stderr, flush=True)
        emit_json(summary.to_dict(final_status, log_path=log_path))
        return 1 if paused_by_source else 0
