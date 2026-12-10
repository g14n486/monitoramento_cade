"""The ``dict`` commands of the builder's command line: status, version, versions, restore, rebuild-history."""

import argparse
import json
import sqlite3
import sys

from cade_case_store.database import acquire_database_lock
from run_toolkit.config import AppConfig
from case_timeline_builder.dictionary_versions.version_store import changes_of_version, ensure_dictionary_tables, list_versions
from case_timeline_builder.dictionary_versions.versioning import dictionary_status, rebuild_history_from_git, restore_dictionary, version_dictionary


def add_dictionary_commands(commands: argparse._SubParsersAction) -> list[argparse.ArgumentParser]:
    """Adds ``dict`` and its subcommands; returns the subcommands, which take ``--config`` like every other command."""
    dictionary = commands.add_parser("dict", help="Versões do dicionário de escritórios e consultorias: o CSV é a fonte, a base guarda cada versão")
    subcommands = dictionary.add_subparsers(dest="dict_command", required=True)
    status = subcommands.add_parser("status", help="A versão vigente e o que os CSV mudaram desde ela")
    version = subcommands.add_parser("version", help="Guardar os CSV atuais como nova versão, com autor e motivo")
    versions = subcommands.add_parser("versions", help="Listar as versões (ou as mudanças de uma, com --versao)")
    restore = subcommands.add_parser("restore", help="Reescrever os CSV de uma versão guardada, conferidos pelo hash")
    rebuild = subcommands.add_parser("rebuild-history", help="Base sem versões: refazer o histórico a partir dos commits do git")
    version.add_argument("--autor", required=True, help="Quem versiona")
    version.add_argument("--mensagem", required=True, help="O que mudou e por quê")
    versions.add_argument("--versao", type=int, default=0, help="Mostrar as mudanças desta versão")
    restore.add_argument("--versao", type=int, default=0, help="A versão a restaurar (padrão: a última)")
    restore.add_argument("--sobrescrever", action="store_true", help="Sobrescrever edições ainda não versionadas")
    return [status, version, versions, restore, rebuild]


def run_dictionary_command(connection: sqlite3.Connection, args: argparse.Namespace, config: AppConfig) -> int:
    ensure_dictionary_tables(connection)
    dict_dir, lock = config.paths.dict_dir, config.paths.data / ".cade.lock"
    if args.dict_command == "status":
        result: object = dictionary_status(connection, dict_dir)
    elif args.dict_command == "versions":
        result = changes_of_version(connection, args.versao) if args.versao else list_versions(connection)
    elif args.dict_command == "restore":
        result = restore_dictionary(connection, dict_dir, version=args.versao or None, overwrite=args.sobrescrever)
    else:
        with acquire_database_lock(lock):
            result = (version_dictionary(connection, dict_dir, author=args.autor, message=args.mensagem).to_dict() if args.dict_command == "version"
                      else rebuild_history_from_git(connection, dict_dir))
    print(json.dumps(result, ensure_ascii=False, indent=2), file=sys.stdout)
    return 0
