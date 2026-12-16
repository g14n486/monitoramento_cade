"""Command line of the AI stage, in the order a run goes: plan (free) and export-packs; pending (free) and run, the only commands that call the
model (``runner/``, files only, no database); import-answers, proposals, promote, suggest-terms; agreement, gold-template, score-gold; and the
readings by document (plan-readings, export-readings, import-readings)."""

import argparse
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path

from run_toolkit.config import AppConfig, load_config
from case_store.database import acquire_database_lock, open_database
from dictionaries.dictionaries import load_dictionaries
from run_toolkit.exceptions import CadeError
from case_store.identifiers import normalize_process_number
from ai_reading.answers.answer_import import evaluate_answers
from ai_reading.cloze.protocols import ORIGINAL, PROTOCOLS
from ai_reading.dictionary_suggestions import suggest_terms
from ai_reading.reading.commands import READING_COMMANDS, add_reading_commands, run_reading_command
from ai_reading.runner.cli import RUNNER_COMMANDS, add_runner_commands, run_runner_command
from ai_reading.reports.agreement import pairwise_agreement
from ai_reading.reports.combined_runs import consolidate_runs
from ai_reading.reports.gold_file import eligible_items, read_gold, write_gold_template
from ai_reading.reports.gold_scores import paired_comparisons, score_against_gold
from ai_reading.packs.pack_builder import CLOZE_FORMAT_NAME, PAGES_FORMAT_NAME, build_packs
from ai_reading.storage.pack_files import read_jsonl, write_jsonl
from ai_reading.reports.plan import summarize_plan
from ai_reading.answers.producer import producer_of
from ai_reading.storage.proposal_storage import list_proposals, promote, save_verdict
from ai_reading.storage.proposal_tables import ensure_ai_tables
from ai_reading.reports.report_files import write_report
from ai_reading.reports.run_record import answer_run_record, export_run_record, read_run_record, write_run_record
from document_text.document_text import text_reader
from timeline_builder.storage.timeline_tables import ensure_timeline_tables
from document_text.text_store import text_store_in
from run_toolkit.clock import utc_now_iso
from run_toolkit.json_output import emit_json


def _parse(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="ai-reading", description="Etapa de IA: pacotes de um documento para o modelo, a execução pelo CLI do Claude Code (run) e a conferência do que volta; só registra o que uma pessoa confirma")
    commands = parser.add_subparsers(dest="command", required=True)
    plan = commands.add_parser("plan", help="Sem custo: quantas linhas esperam, quantos pacotes saem, o tamanho e por que algumas não saem")
    export = commands.add_parser("export-packs", help="Gravar os pacotes em um arquivo JSONL (nada é enviado a lugar nenhum)")
    importer = commands.add_parser("import-answers", help="Ler respostas JSONL, conferir cada uma contra o seu pacote e guardar como proposta")
    report = commands.add_parser("report", help="Consolidar registros de execução (*.run.json) num relatório: custo estimado, rendimento e gargalos")
    proposals = commands.add_parser("proposals", help="Listar propostas (válidas, rejeitadas, sem resposta, promovidas) e se estão desatualizadas")
    confirm = commands.add_parser("promote", help="Registrar uma proposta válida como valor do processo, em nome de quem a confirmou")
    suggest = commands.add_parser("suggest-terms", help="Levar as respostas confirmadas de dicionario_termo a dict/sugestoes.csv, para uma pessoa decidir")
    agreement = commands.add_parser("agreement", help="Concordância entre modelos ou protocolos nas mesmas perguntas (proporção, kappa de Cohen, divergências)")
    gold_template = commands.add_parser("gold-template", help="Amostra fixa de itens respondidos num CSV para uma pessoa responder, sem mostrar a resposta dos modelos")
    score_gold = commands.add_parser("score-gold", help="Cada modelo e protocolo contra o gabarito: acurácia com IC 95%%, precisão, recall e tipos de erro")
    for sub in (agreement, score_gold):
        sub.add_argument("--variable", required=True, help="A variável avaliada (rito, cnae_dono, …)")
    gold_template.add_argument("--output", type=Path, required=True, help="O CSV do gabarito a preencher")
    gold_template.add_argument("--amostra", type=int, default=60, help="Quantos itens sortear")
    gold_template.add_argument("--semente", type=int, default=1, help="A mesma semente sorteia a mesma amostra")
    score_gold.add_argument("--gabarito", type=Path, required=True, help="O CSV preenchido por uma pessoa")
    for sub in (plan, export, importer, report, proposals, confirm, suggest, agreement, gold_template, score_gold):
        sub.add_argument("--config", type=Path, default=Path("config.toml"))
    for sub in (plan, export, proposals):
        sub.add_argument("case_number", nargs="?", help="Número do processo (padrão: todos)")
    for sub in (plan, export, gold_template):
        sub.add_argument("--variable", default="", help="Só esta variável (rito, complexidade, representadas, jurisprudencia; só quando pedidas: conferencia, cnae_dono, consultoria_papel, escritorio_assinatura, dicionario_termo)")
        sub.add_argument("--formato", dest="pack_format", choices=(PAGES_FORMAT_NAME, CLOZE_FORMAT_NAME), default=PAGES_FORMAT_NAME,
                         help="paginas (versão 2: páginas e trecho escrito) ou lacunas (versão 3: opções fechadas e prova por número do trecho; rito e as perguntas por item)")
        sub.add_argument("--protocolo", dest="cloze_protocol", choices=tuple(PROTOCOLS), default=ORIGINAL.number,
                         help="Só para lacunas: 1 (original), 2 (prova antes da resposta e opções embaralhadas) ou 3 (como 2, sem os fatos já supostos)")
    export.add_argument("--output", type=Path, required=True, help="Arquivo JSONL de saída")
    importer.add_argument("--packs", type=Path, required=True, help="O JSONL gerado por export-packs")
    importer.add_argument("--answers", type=Path, required=True, help="JSONL com pack_id, answer, quote, page (ou answer nulo e reason)")
    importer.add_argument("--model", required=True, help="Quem respondeu (nome e versão do modelo, ou a pessoa); fica gravado na proposta")
    report.add_argument("--runs", type=Path, nargs="+", required=True, help="Os arquivos *.run.json de export-packs e import-answers")
    report.add_argument("--output", type=Path, required=True, help="Prefixo do relatório: grava <prefixo>.report.json e <prefixo>.report.md")
    proposals.add_argument("--status", default="", help="valida, rejeitada, sem_resposta ou promovida")
    proposals.add_argument("--variable", default="")
    confirm.add_argument("case_number")
    confirm.add_argument("--pack-id", required=True)
    confirm.add_argument("--reviewer", required=True, help="Quem conferiu o trecho no documento")
    confirm.add_argument("--model", dest="answered_by", default="", help="De quem é a resposta confirmada, quando mais de um modelo respondeu ao pacote")
    add_runner_commands(commands)
    add_reading_commands(commands)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse(argv)
    if args.command in RUNNER_COMMANDS:  # before any database: the runner reads and writes files only
        return run_runner_command(args)
    try:
        config = load_config(args.config)
        with closing(open_database(config.paths.data / "cade.sqlite3")) as connection:
            ensure_timeline_tables(connection)
            ensure_ai_tables(connection)
            number = normalize_process_number(args.case_number) if getattr(args, "case_number", "") else ""
            if args.command in READING_COMMANDS:
                return run_reading_command(connection, args, number, config)
            return _COMMANDS[args.command](connection, args, number, config)
    except (CadeError, OSError, ValueError, sqlite3.Error) as exc:
        emit_json({"erro": str(exc)}, sys.stderr)
        return 1


def _batch(connection: sqlite3.Connection, args: argparse.Namespace, number: str, config: AppConfig):
    return build_packs(connection, load_dictionaries(config.paths.dict_dir), text_reader(config.paths.data, text_store_in(config.paths.data)),
                       normalized_number=number, variable=args.variable, pack_format=args.pack_format,
                       cloze_protocol=PROTOCOLS[args.cloze_protocol])


def _plan(connection: sqlite3.Connection, args: argparse.Namespace, number: str, config: AppConfig) -> int:
    emit_json(summarize_plan(_batch(connection, args, number, config)))
    return 0


def _export(connection: sqlite3.Connection, args: argparse.Namespace, number: str, config: AppConfig) -> int:
    started_at, clock = utc_now_iso(), time.perf_counter()
    batch = _batch(connection, args, number, config)
    record = export_run_record(batch, time.perf_counter() - clock, started_at, str(args.output))
    write_jsonl(args.output, batch.packs)
    write_run_record(args.output, record)
    emit_json(record)
    return 0


def _import(connection: sqlite3.Connection, args: argparse.Namespace, number: str, config: AppConfig) -> int:
    started_at, clock = utc_now_iso(), time.perf_counter()
    packs = read_jsonl(args.packs)
    evaluated = evaluate_answers(packs, read_jsonl(args.answers))
    with acquire_database_lock(config.paths.data / ".cade.lock"):
        for pack, response, verdict in evaluated.answered:
            save_verdict(connection, pack, verdict, producer_of(response, args.model))
    record = answer_run_record(packs, evaluated.answered, started_at=started_at, seconds=time.perf_counter() - clock, model=args.model,
                               packs_file=str(args.packs), answers_file=str(args.answers))
    write_run_record(args.answers, record)
    emit_json({**record, "pacote_desconhecido": evaluated.unknown_pack_ids})
    return 0


def _report(connection: sqlite3.Connection, args: argparse.Namespace, number: str, config: AppConfig) -> int:
    report = consolidate_runs([read_run_record(path) for path in args.runs])
    json_path, markdown_path = write_report(args.output, report)
    emit_json({**report, "relatorio": [str(json_path), str(markdown_path)]})
    return 0


def _proposals(connection: sqlite3.Connection, args: argparse.Namespace, number: str, config: AppConfig) -> int:
    emit_json(list_proposals(connection, normalized_number=number, status=args.status, variable=args.variable))
    return 0


def _promote(connection: sqlite3.Connection, args: argparse.Namespace, number: str, config: AppConfig) -> int:
    with acquire_database_lock(config.paths.data / ".cade.lock"):
        proposal = promote(connection, number, args.pack_id, args.reviewer, args.answered_by)
    emit_json({"registrado": {"processo": proposal["case_number"], "variavel": proposal["variable"], "fonte": proposal["source_ref"], "valor": proposal["answer"]}})
    return 0


def _suggest_terms(connection: sqlite3.Connection, args: argparse.Namespace, number: str, config: AppConfig) -> int:
    emit_json(suggest_terms(connection, config.paths.dict_dir, load_dictionaries(config.paths.dict_dir)))
    return 0


def _agreement(connection: sqlite3.Connection, args: argparse.Namespace, number: str, config: AppConfig) -> int:
    emit_json(pairwise_agreement(list_proposals(connection, variable=args.variable)))
    return 0


def _gold_template(connection: sqlite3.Connection, args: argparse.Namespace, number: str, config: AppConfig) -> int:
    if not args.variable:
        raise ValueError("Informe a variável do gabarito (--variable).")
    batch = _batch(connection, args, number, config)
    sample = write_gold_template(args.output, eligible_items(batch.packs, batch.skipped), sample_size=args.amostra, seed=args.semente)
    emit_json({"itens": len(sample), "arquivo": str(args.output)})
    return 0


def _score_gold(connection: sqlite3.Connection, args: argparse.Namespace, number: str, config: AppConfig) -> int:
    gold = {item: label for item, label in read_gold(args.gabarito).items() if item[1] == args.variable}
    proposals = list_proposals(connection, variable=args.variable)
    emit_json({"itens_no_gabarito": len(gold), "produtores": score_against_gold(proposals, gold), "comparacoes_pareadas": paired_comparisons(proposals, gold)})
    return 0


_COMMANDS = {"plan": _plan, "export-packs": _export, "import-answers": _import, "report": _report, "proposals": _proposals, "promote": _promote,
             "suggest-terms": _suggest_terms, "agreement": _agreement, "gold-template": _gold_template, "score-gold": _score_gold}
