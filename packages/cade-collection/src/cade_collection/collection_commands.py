import json
import sys
from datetime import timedelta

from .exceptions import SourcePaused


def emit(record, stream=None):
    print(json.dumps(record, ensure_ascii=False), file=stream or sys.stdout, flush=True)


def split_date_range(start, end, days):
    if days < 1:
        raise ValueError("window_days deve ser positivo.")
    while start <= end:
        last = min(end, start + timedelta(days=days - 1))
        yield start.strftime("%d/%m/%Y"), last.strftime("%d/%m/%Y")
        start = last + timedelta(days=1)


def selecionar_tipos(args, config, case_collection):
    options = case_collection.listar_tipos_processos()
    if not args.case_type:
        return [option["codigo"] for option in options]
    requested = config["sources"]["sei"]["case_types"].get(args.case_type, args.case_type)
    selected = [option["codigo"] for option in options
                if option["codigo"] == requested or requested.casefold() in option["tipo"].casefold()]
    if not selected:
        raise ValueError(f"Tipo de processo ausente do formulário: {args.case_type}")
    return selected


def descobrir_processos(args, config, case_collection):
    periods = list(split_date_range(args.start, args.end, config["collection"]["window_days"])) if args.start else [("", "")]
    cases = {}
    failures = 0
    for kind in selecionar_tipos(args, config, case_collection):
        for start, end in periods:
            try:
                found = case_collection.discover_cases(kind, start, end)
                cases.update((case["id"], case) for case in found)
            except SourcePaused:
                raise
            except (OSError, ValueError) as exc:
                emit(dict(tipo=kind, inicio=start, fim=end, erro=str(exc)), sys.stderr)
                failures += 1
    return list(cases.values()), failures


def execute_collection_request(args, config, case_collection):
    acervo = case_collection.acervo
    try:
        if getattr(args, "case", None):
            cases = [case_collection.find_case_by_number(args.case)]
            failures = 0
        else:
            cases, failures = descobrir_processos(args, config, case_collection)
        # The complete list is available before visiting individual cases.
        for case in cases:
            try:
                if args.command == "collect":
                    case_collection.collect_case(case)
                else:
                    case_collection.coletar_autuacao(case)
                emit(acervo.consultar_processos(numero=case["number"])[0])
            except SourcePaused:
                raise
            except (OSError, ValueError) as exc:
                emit(dict(numero_processo=case["number"], erro=str(exc)), sys.stderr)
                failures += 1
    finally:
        acervo.exportar_lista()
    emit(dict(processos=len(cases), pendencias=failures), sys.stderr)
    return int(bool(failures))
