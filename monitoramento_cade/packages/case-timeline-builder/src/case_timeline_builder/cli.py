"""Command line: build the timeline, list the documents to read, record what was read, show current values, generate docs."""

import argparse
import json
import sqlite3
import sys
from contextlib import closing
from dataclasses import asdict
from datetime import date
from pathlib import Path

from cade_case_store.case_repository import CaseRepository
from run_toolkit.config import AppConfig, load_config
from cade_case_store.database import acquire_database_lock, checkpoint_database, open_database, optimize_database
from run_toolkit.exceptions import CadeError
from cade_case_store.identifiers import normalize_process_number
from case_timeline_builder.domain.current_values import current_values_as_of
from case_timeline_builder.dictionary_cli import add_dictionary_commands, run_dictionary_command
from case_timeline_builder.pattern_cli import add_pattern_command, run_pattern_command
from case_timeline_builder.proof_cli import add_proof_commands, run_proof_command
from case_timeline_builder.dictionary_versions.version_store import ensure_dictionary_tables
from case_timeline_builder.dictionary_versions.versioning import load_version_dictionaries
from case_timeline_builder.domain.dictionaries import load_dictionaries
from case_timeline_builder.docs_generator import DOCS_DIR_DEFAULT, check_docs, write_docs
from case_timeline_builder.storage.entry_storage import list_rows, record_value
from case_timeline_builder.events.state_as_of import state_as_of
from case_timeline_builder.extraction.case_documents import text_reader
from case_timeline_builder.audit.mention_report import MentionFilter, mentions_of_case, summarize
from case_timeline_builder.storage.extraction_storage import list_events, list_observations, list_participations
from case_timeline_builder.pipeline import build_case_timelines
from case_timeline_builder.domain.timeline_entry import TO_FILL
from case_timeline_builder.storage.timeline_tables import ensure_timeline_tables
from case_timeline_builder.extraction.text_store import text_store_of
from run_toolkit.json_output import emit_json

_LISTING_FIELDS = ("case_number", "variable", "document_kind", "source_document_id", "source_title", "effective_date", "date_basis", "public_url", "local_file", "access_status", "trigger_status")


def _parse(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="case-timeline-builder", description="Linha do tempo documental dos processos: variáveis preenchidas a partir de documentos específicos (sem IA)")
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="Reconstruir as linhas derivadas (não apaga valores registrados)")
    to_fill = commands.add_parser("to-fill", help="Listar os documentos a ler para preencher variáveis")
    record = commands.add_parser("record", help="Registrar o valor lido de um documento")
    show = commands.add_parser("show", help="Mostrar o valor atual de cada variável de um processo")
    participations = commands.add_parser("participations", help="Listar a participação de consultorias e escritórios, com o documento que a comprova")
    chronology = commands.add_parser("chronology", help="Cronologia de fatos datados do processo (rito, classe, decisões), cada um com o documento que o prova")
    party_roles = commands.add_parser("party-roles", help="Papel de cada interessado (denunciante, representada, requerente, advogado) e o documento que o prova")
    mentions = commands.add_parser("mentions", help="Auditar: onde as palavras dos dicionários de termos aparecem, com o contexto e se alguma regra já as lê")
    observations = commands.add_parser("observations", help="Listar valores extraídos dos documentos (CNPJ, CNAE, OAB, valores), mesmo sem dono provado")
    dictionaries = commands.add_parser("dictionaries", help="Conferir os dicionários (CSV) e mostrar o que foi carregado")
    docs = commands.add_parser("docs", help="Gerar (ou conferir) a documentação derivada dos registros")
    dictionary_commands = add_dictionary_commands(commands)
    patterns = add_pattern_command(commands)
    proof_commands = add_proof_commands(commands)
    for sub in (build, patterns, *proof_commands, to_fill, record, show, participations, chronology, party_roles, mentions, observations, dictionaries, docs, *dictionary_commands):
        sub.add_argument("--config", type=Path, default=Path("config.toml"))
    build.add_argument("case_number", nargs="?", help="Número do processo (padrão: todos os coletados)")
    build.add_argument("--dictionary-version", type=int, default=0, help="Usar esta versão guardada do dicionário em vez dos CSV atuais")
    build.add_argument("--full", action="store_true", help="Refazer todos os processos, mesmo os que não mudaram desde o último build")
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
    chronology.add_argument("case_number", nargs="?", help="Número do processo (padrão: todos)")
    party_roles.add_argument("case_number", nargs="?", help="Número do processo (padrão: todos)")
    chronology.add_argument("--type", default="", help="Só este tipo de fato, ex.: instauracao, classe_convertida, rito_convertido, complexidade_declarada")
    chronology.add_argument("--attribute", default="", choices=["", "classe", "rito", "complexidade", "resultado", "acordo"], help="Só os fatos que mudam este atributo")
    chronology.add_argument("--sei-document", default="", help="Só o que vem deste documento SEI (número)")
    chronology.add_argument("--as-of", default="", help="AAAA-MM-DD: em vez da lista, a classe, o rito e a complexidade vigentes nesse dia (exige o número do processo)")
    mentions.add_argument("case_number", help="Número do processo")
    mentions.add_argument("--topic", action="append", default=[], help="Assunto de dict/termos_*.csv (repita para vários), ex.: rito_ordinario, complexidade")
    mentions.add_argument("--kind", default="", help="Só documentos deste tipo, ex.: despacho_sg")
    mentions.add_argument("--sei-document", default="", help="Só este documento SEI (número)")
    mentions.add_argument("--uncovered", action="store_true", help="Só as menções que nenhuma regra de texto lê hoje (candidatas a regra ou ruído)")
    mentions.add_argument("--summary", action="store_true", help="Só a contagem por assunto e tipo de documento")
    mentions.add_argument("--context", type=int, default=160, help="Caracteres de contexto antes e depois (padrão 160)")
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
        if args.command in ("patterns", "extract", "mostrar"):  # read-only: never through open_database, which creates and migrates
            emit_json(run_pattern_command(args, config) if args.command == "patterns" else run_proof_command(args, config))
            return 0
        with closing(open_database(config.paths.data / "cade.sqlite3")) as connection:
            if args.command == "dict":  # the version tables are created only here, never by the other commands
                return run_dictionary_command(connection, args, config)
            ensure_timeline_tables(connection)
            number = normalize_process_number(args.case_number) if getattr(args, "case_number", "") else ""
            if args.command == "build":
                return _build(connection, config, number, args)
            if args.command == "dictionaries":
                return _dictionaries(config)
            return _READERS[args.command](connection, args, number, config)
    except (CadeError, OSError, ValueError, sqlite3.Error) as exc:
        emit_json({"erro": str(exc)}, sys.stderr)
        return 1


def _docs(args: argparse.Namespace) -> int:
    if args.check:
        stale = check_docs(args.output)
        emit_json({"desatualizados": stale})
        return 1 if stale else 0
    emit_json({"escritos": write_docs(args.output)})
    return 0


def _build(connection: sqlite3.Connection, config: AppConfig, number: str, args: argparse.Namespace) -> int:
    dictionary_version = args.dictionary_version
    if dictionary_version:
        ensure_dictionary_tables(connection)
        dictionaries = load_version_dictionaries(connection, dictionary_version)
    else:
        dictionaries = load_dictionaries(config.paths.dict_dir)
    with acquire_database_lock(config.paths.data / ".cade.lock"):
        summary = build_case_timelines(connection, dictionaries, config.paths.data, text_store_of(config.paths), number, full=args.full)
        optimize_database(connection)
        checkpoint_database(connection)
    emit_json(summary.to_dict())
    return 0


def _to_fill(connection: sqlite3.Connection, args: argparse.Namespace, number: str, config: AppConfig) -> int:
    rows = list_rows(connection, normalized_number=number, variable=args.variable, document_kind=args.document_kind, status=TO_FILL)
    emit_json([{field: row[field] for field in _LISTING_FIELDS} | {"source_ref": row["source_ref"]} for row in rows if not row["invalidated_by"]])
    return 0


def _record(connection: sqlite3.Connection, args: argparse.Namespace, number: str, config: AppConfig) -> int:
    record_value(connection, number, args.variable, args.source_ref, json.loads(args.value), args.recorded_by)
    emit_json({"registrado": {"processo": number, "variavel": args.variable, "fonte": args.source_ref}})
    return 0


def _show(connection: sqlite3.Connection, args: argparse.Namespace, number: str, config: AppConfig) -> int:
    rows = list_rows(connection, normalized_number=number)
    if not rows:
        raise ValueError(f"Sem linhas para o processo {number}; rode 'case-timeline-builder build'.")
    emit_json({"case_number": rows[0]["case_number"], "as_of": args.as_of, "variables": current_values_as_of(rows, args.as_of)})
    return 0


def _participations(connection: sqlite3.Connection, args: argparse.Namespace, number: str, config: AppConfig) -> int:
    entity = _resolve_entity(config, args.entity)
    emit_json(list_participations(connection, normalized_number=number, entity_name=entity, sei_document_id=args.sei_document, beneficiary_party=args.party, relation=args.relation))
    return 0


def _observations(connection: sqlite3.Connection, args: argparse.Namespace, number: str, config: AppConfig) -> int:
    emit_json(list_observations(connection, normalized_number=number, kind=args.kind, sei_document_id=args.sei_document, unattributed_only=args.unattributed))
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
    emit_json({"pasta": str(config.paths.dict_dir), "entidades": len(loaded.entities), "pessoas": sum(len(e.people) for e in loaded.entities),
           "impressao_digital": loaded.fingerprint})
    return 0


def _chronology(connection: sqlite3.Connection, args: argparse.Namespace, number: str, config: AppConfig) -> int:
    events = list_events(connection, normalized_number=number, event_type=args.type, attribute=args.attribute, sei_document_id=args.sei_document)
    if not args.as_of:
        emit_json(events)
        return 0
    if not number:
        raise ValueError("--as-of exige o número do processo.")
    emit_json({"processo": events[0]["case_number"] if events else number, "as_of": args.as_of, "estado": state_as_of(list_events(connection, normalized_number=number), args.as_of)})
    return 0


def _mentions(connection: sqlite3.Connection, args: argparse.Namespace, number: str, config: AppConfig) -> int:
    case = next(iter(CaseRepository(connection).query_cases(normalized_number=number)), None)
    if case is None or not case.is_case_page_collected:
        raise ValueError(f"Processo {args.case_number} não coletado.")
    selection = MentionFilter(tuple(args.topic), args.kind, args.sei_document, args.uncovered, args.context)
    found = mentions_of_case(case, load_dictionaries(config.paths.dict_dir), text_reader(config.paths.data, text_store_of(config.paths)), selection)
    emit_json(summarize(found) if args.summary else [{"processo": case.formatted_number, **asdict(m)} for m in found])
    return 0


def _party_roles(connection: sqlite3.Connection, args: argparse.Namespace, number: str, config: AppConfig) -> int:
    rows = connection.execute("SELECT v.* FROM v_case_timeline_party_roles v JOIN cases c ON c.formatted_number = v.case_number"
                              + (" WHERE c.normalized_number = ?" if number else ""), (number,) if number else ()).fetchall()
    emit_json([dict(row) for row in rows])
    return 0


_READERS = {"party-roles": _party_roles, "mentions": _mentions, "chronology": _chronology, "to-fill": _to_fill, "record": _record, "show": _show, "participations": _participations, "observations": _observations}

if __name__ == "__main__":
    sys.exit(main())

