"""The ``dict`` commands of the builder's command line.

Versions: status, version, versions, restore, rebuild-history. Suggestions waiting in ``dict/sugestoes.csv``: impact (what
each pending one would find, by the build's own analysis) and apply (the decisions a person wrote).
"""

import argparse
import json
import sqlite3
import sys

from cade_case_store.case_repository import CaseRepository
from cade_case_store.database import acquire_database_lock
from run_toolkit.config import AppConfig
from case_timeline_builder.dictionary_suggestions.apply import apply_decisions
from case_timeline_builder.dictionary_suggestions.impact import found_by_analysis, suggestion_impacts, with_impact
from case_timeline_builder.dictionary_suggestions.suggestion import PENDING
from case_timeline_builder.dictionary_suggestions.suggestion_file import read_suggestions, write_suggestions
from case_timeline_builder.dictionary_versions.version_store import changes_of_version, ensure_dictionary_tables, has_dictionary_tables, list_versions
from case_timeline_builder.dictionary_versions.versioning import (DictionaryVersionError, dictionary_status, rebuild_history_from_git, restore_dictionary,
                                                                 version_dictionary)
from case_timeline_builder.domain.dictionaries import load_dictionaries
from case_timeline_builder.extraction.case_documents import text_reader
from case_timeline_builder.extraction.text_store import text_store_of
from case_timeline_builder.dictionary_suggestions.last_build import found_by_last_build

DEFAULT_IMPACT_CASES = 200


def add_dictionary_commands(commands: argparse._SubParsersAction) -> list[argparse.ArgumentParser]:
    """Adds ``dict`` and its subcommands; returns the subcommands, which take ``--config`` like every other command."""
    dictionary = commands.add_parser("dict", help="Dicionário de escritórios e consultorias: versões na base e sugestões a decidir")
    subcommands = dictionary.add_subparsers(dest="dict_command", required=True)
    status = subcommands.add_parser("status", help="A versão vigente e o que os CSV mudaram desde ela")
    version = subcommands.add_parser("version", help="Guardar os CSV atuais como nova versão, com autor e motivo")
    versions = subcommands.add_parser("versions", help="Listar as versões (ou as mudanças de uma, com --versao)")
    restore = subcommands.add_parser("restore", help="Reescrever os CSV de uma versão guardada, conferidos pelo hash")
    rebuild = subcommands.add_parser("rebuild-history", help="Base sem versões: refazer o histórico a partir dos commits do git")
    impact = subcommands.add_parser("impact", help="Preencher em sugestoes.csv o que cada sugestão pendente encontraria nos processos")
    apply = subcommands.add_parser("apply", help="Aplicar as decisões (aceitar/rejeitar) escritas em sugestoes.csv")
    version.add_argument("--autor", required=True, help="Quem versiona")
    version.add_argument("--mensagem", required=True, help="O que mudou e por quê")
    versions.add_argument("--versao", type=int, default=0, help="Mostrar as mudanças desta versão")
    restore.add_argument("--versao", type=int, default=0, help="A versão a restaurar (padrão: a última)")
    restore.add_argument("--sobrescrever", action="store_true", help="Sobrescrever edições ainda não versionadas")
    impact.add_argument("--max-processos", type=int, default=DEFAULT_IMPACT_CASES, help="Quantos processos coletados analisar, no máximo")
    return [status, version, versions, restore, rebuild, impact, apply]


def run_dictionary_command(connection: sqlite3.Connection, args: argparse.Namespace, config: AppConfig) -> int:
    dict_dir = config.paths.dict_dir
    if args.dict_command == "impact":
        result: object = _measure_pending(connection, config, args.max_processos)
    elif args.dict_command == "apply":
        result = apply_decisions(dict_dir)
    else:
        result = _run_version_command(connection, args, config)
    print(json.dumps(result, ensure_ascii=False, indent=2), file=sys.stdout)
    return 0


_CREATE_THE_TABLES = ("version", "rebuild-history")  # only these write; looking at a database never adds tables to it


def _run_version_command(connection: sqlite3.Connection, args: argparse.Namespace, config: AppConfig) -> object:
    if args.dict_command not in _CREATE_THE_TABLES and not has_dictionary_tables(connection):
        raise DictionaryVersionError("A base ainda não tem versões do dicionário: crie a primeira com 'dict version' ou, do git, com 'dict rebuild-history'.")
    ensure_dictionary_tables(connection)
    dict_dir = config.paths.dict_dir
    if args.dict_command == "status":
        return dictionary_status(connection, dict_dir)
    if args.dict_command == "versions":
        return changes_of_version(connection, args.versao) if args.versao else list_versions(connection)
    if args.dict_command == "restore":
        return restore_dictionary(connection, dict_dir, version=args.versao or None, overwrite=args.sobrescrever)
    with acquire_database_lock(config.paths.data / ".cade.lock"):
        if args.dict_command == "version":
            return version_dictionary(connection, dict_dir, author=args.autor, message=args.mensagem).to_dict()
        return rebuild_history_from_git(connection, dict_dir)


def _measure_pending(connection: sqlite3.Connection, config: AppConfig, max_cases: int) -> dict[str, int]:
    """Reads only; the texts come through the build's reader and its cache."""
    suggestions = read_suggestions(config.paths.dict_dir)
    pending = [s for s in suggestions if s.decision == PENDING]
    if not pending:
        return {"pendentes": 0, "processos_analisados": 0, "processos_coletados": 0}
    collected = [case for case in CaseRepository(connection).query_cases() if case.is_case_page_collected]
    cases = collected[:max_cases]
    dictionaries, read_text = load_dictionaries(config.paths.dict_dir), text_reader(config.paths.data, text_store_of(config.paths))
    already_found, reused = found_by_last_build(connection, dictionaries, found_by_analysis(dictionaries, read_text))
    impacts = suggestion_impacts(cases, dictionaries, read_text, pending, already_found=already_found)
    write_suggestions(config.paths.dict_dir, [with_impact(s, impacts[s.suggestion_id]) if s.decision == PENDING else s for s in suggestions])
    return {"pendentes": len(pending), "processos_analisados": len(cases), "processos_coletados": len(collected),
            "processos_com_o_ultimo_build_reaproveitado": len(reused)}
