"""Command line: build the timeline, list the documents to read, record what was read, show current values, generate docs."""

import argparse
import json
import sqlite3
import sys
from contextlib import closing
from datetime import date
from pathlib import Path

from cade_core.config import AppConfig, load_config
from cade_core.database import acquire_database_lock, checkpoint_database, open_database
from cade_core.exceptions import CadeError
from cade_core.identifiers import normalize_process_number
from .current_values import current_values_as_of
from cade_core.dictionaries import load_dictionaries
from .docs_generator import DOCS_DIR_DEFAULT, check_docs, write_docs
from .entry_storage import list_rows, record_value
from .extraction_storage import list_observations, list_participations
from .pipeline import build_case_timelines
from .timeline_entry import TO_FILL
from .timeline_tables import ensure_timeline_tables

_LISTING_FIELDS = ("case_number", "variable", "document_kind", "source_document_id", "source_title", "effective_date", "date_basis", "public_url", "local_file", "access_status", "trigger_status")


def _emit(payload: object, stream=None) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2), file=stream or sys.stdout)


def _parse(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="case-timeline-builder", description="Linha do tempo documental dos processos: variáveis preenchidas a partir de documentos específicos (sem IA)")
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="Reconstruir as linhas derivadas (não apaga valores registrados)")
    to_fill = commands.add_parser("to-fill", help="Listar os documentos a ler para preencher variáveis")
    record = commands.add_parser("record", help="Registrar o valor lido de um documento")
    show = commands.add_parser("show", help="Mostrar o valor atual de cada variável de um processo")
    participations = commands.add_parser("participations", help="Listar a participação de consultorias e escritórios, com o documento que a comprova")
    observations = commands.add_parser("observations", help="Listar valores extraídos dos documentos (CNPJ, CNAE, OAB, valores), mesmo sem dono provado")
    dictionaries = commands.add_parser("dictionaries", help="Conferir os dicionários (CSV) e mostrar o que foi carregado")
    docs = commands.add_parser("docs", help="Gerar (ou conferir) a documentação derivada dos registros")
    for sub in (build, to_fill, record, show, participations, observations, dictionaries, docs):
        sub.add_argument("--config", type=Path, default=Path("config.toml"))
    build.add_argument("case_number", nargs="?", help="Número do processo (padrão: todos os coletados)")
    to_fill.add_argument("case_number", nargs="?", help="Número do processo (padrão: todos)")
    to_fill.add_argument("--variable", default="", help="Só esta variável, ex.: representadas")
    to_fill.add_argument("--document-kind", default="", help="Só este tipo de documento, ex.: despacho_instauracao")
    record.add_argument("case_number")
    record.add_argument("--variable", required=True)
    record.add_argument("--source-ref", required=True, help="Referência da linha, ex.: protocol:1859894 (veja em to-fill)")
    record.add_argument("--value", required=True, help='Valor em JSON, ex.: \'{"representadas": ["Empresa A"]}\'')
    record.add_argument("--recorded-by", required=True, help="Quem leu o documento e registrou o valor")
    show.add_argument("case_number")
    show.add_argument("--as-of", default=date.today().isoformat(), help="Data AAAA-MM-DD (padrão: hoje)")
    for listing in (participations, observations):
        listing.add_argument("case_number", nargs="?", help="Número do processo (padrão: todos)")
        listing.add_argument("--sei-document", default="", help="Só o que vem deste documento SEI (número)")
    participations.add_argument("--entity", default="", help="Só este escritório ou consultoria do dicionário (nome ou apelido), ex.: \"LCA Consultores\"")
    participations.add_argument("--party", default="", help="Só a participação em favor desta parte (nome como no processo)")
    participations.add_argument("--relation", default="", choices=["", "representacao", "assessoria_economica", "mencao"], help="Só este tipo de relação")
    observations.add_argument("--kind", default="", help="cnae, cnpj, oab, valor_monetario, processo_citado ou documento_sei_citado")
    observations.add_argument("--unattributed", action="store_true", help="Só os valores sem dono provado (com os candidatos)")
    docs.add_argument("--check", action="store_true", help="Só conferir se a documentação está atualizada")
    docs.add_argument("--output", type=Path, default=Path(DOCS_DIR_DEFAULT))
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse(argv)
    try:
        if args.command == "docs":
            return _docs(args)
        config = load_config(args.config)
        with closing(open_database(config.paths.data / "cade.sqlite3")) as connection:
            ensure_timeline_tables(connection)
            number = normalize_process_number(args.case_number) if getattr(args, "case_number", "") else ""
            if args.command == "build":
                return _build(connection, config, number)
            if args.command == "dictionaries":
                return _dictionaries(config)
            return _READERS[args.command](connection, args, number, config)
    except (CadeError, OSError, ValueError, sqlite3.Error) as exc:
        _emit({"erro": str(exc)}, sys.stderr)
        return 1


def _docs(args: argparse.Namespace) -> int:
    if args.check:
        stale = check_docs(args.output)
        _emit({"desatualizados": stale})
        return 1 if stale else 0
    _emit({"escritos": write_docs(args.output)})
    return 0


def _build(connection: sqlite3.Connection, config: AppConfig, number: str) -> int:
    with acquire_database_lock(config.paths.data / ".cade.lock"):
        summary = build_case_timelines(connection, load_dictionaries(config.paths.dict_dir), config.paths.data, config.paths.cache / "text", number)
        checkpoint_database(connection)
    _emit(summary.to_dict())
    return 0


def _to_fill(connection: sqlite3.Connection, args: argparse.Namespace, number: str, config: AppConfig) -> int:
    rows = list_rows(connection, normalized_number=number, variable=args.variable, document_kind=args.document_kind, status=TO_FILL)
    _emit([{field: row[field] for field in _LISTING_FIELDS} | {"source_ref": row["source_ref"]} for row in rows if not row["invalidated_by"]])
    return 0


def _record(connection: sqlite3.Connection, args: argparse.Namespace, number: str, config: AppConfig) -> int:
    record_value(connection, number, args.variable, args.source_ref, json.loads(args.value), args.recorded_by)
    _emit({"registrado": {"processo": number, "variavel": args.variable, "fonte": args.source_ref}})
    return 0


def _show(connection: sqlite3.Connection, args: argparse.Namespace, number: str, config: AppConfig) -> int:
    rows = list_rows(connection, normalized_number=number)
    if not rows:
        raise ValueError(f"Sem linhas para o processo {number}; rode 'case-timeline-builder build'.")
    _emit({"case_number": rows[0]["case_number"], "as_of": args.as_of, "variables": current_values_as_of(rows, args.as_of)})
    return 0


def _participations(connection: sqlite3.Connection, args: argparse.Namespace, number: str, config: AppConfig) -> int:
    entity = _resolve_entity(config, args.entity)
    _emit(list_participations(connection, normalized_number=number, entity_name=entity, sei_document_id=args.sei_document, beneficiary_party=args.party, relation=args.relation))
    return 0


def _observations(connection: sqlite3.Connection, args: argparse.Namespace, number: str, config: AppConfig) -> int:
    _emit(list_observations(connection, normalized_number=number, kind=args.kind, sei_document_id=args.sei_document, unattributed_only=args.unattributed))
    return 0


def _resolve_entity(config: AppConfig, text: str) -> str:
    """The dictionary name of the entity called ``text`` (name or alias); the text itself when nothing is asked."""
    if not text:
        return ""
    entity = load_dictionaries(config.paths.dict_dir).entity_called(text)
    if entity is None:
        raise ValueError(f"'{text}' não está nos dicionários (escritorios_de_direito.csv, consultorias_economicas.csv).")
    return entity.name


def _dictionaries(config: AppConfig) -> int:
    loaded = load_dictionaries(config.paths.dict_dir)
    _emit({"pasta": str(config.paths.dict_dir), "entidades": len(loaded.entities), "pessoas": sum(len(e.people) for e in loaded.entities),
           "impressao_digital": loaded.fingerprint})
    return 0


_READERS = {"to-fill": _to_fill, "record": _record, "show": _show, "participations": _participations, "observations": _observations}

if __name__ == "__main__":
    sys.exit(main())
