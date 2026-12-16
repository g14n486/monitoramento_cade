"""Command line: run the exported packs through the model and write the answers file. Then: case-timeline-ai-filler import-answers."""

import argparse
import json
import sys
from pathlib import Path

from case_timeline_ai_runner.run import packs_to_answer, read_jsonl, run_packs
from case_timeline_ai_runner.settings import DEFAULT_RUNNER_SETTINGS, EFFORTS, load_runner_settings
from run_toolkit.config import load_config
from run_toolkit.reading_settings import load_reading_settings


def _parse(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="case-timeline-ai-runner",
                                     description="Responde os pacotes exportados com o modelo (CLI do Claude Code, na assinatura do usuário) e grava o arquivo de respostas")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, help_text in (("pending", "Sem custo: quantos pacotes ainda não têm resposta"), ("run", "Responder os pacotes pendentes; retoma de onde parou")):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--packs", type=Path, required=True, help="JSONL de export-packs")
        command.add_argument("--answers", type=Path, required=True, help="JSONL de respostas (acrescentado; lido para retomar)")
        command.add_argument("--variable", action="append", default=[], help="Só esta variável (repetível)")
        command.add_argument("--limit", type=int, default=0, help="No máximo N pacotes nesta execução")
        command.add_argument("--config", type=Path, default=Path("config.toml"), help="Lê as seções [ai_runner] (modelo, esforço, chamadas simultâneas) e [leitura]")
        command.add_argument("--model", default=None, help="Modelo; sem esta opção vale [ai_runner].model do config.toml")
        command.add_argument("--effort", choices=EFFORTS, default=None, help="Esforço; sem esta opção vale [ai_runner].effort")
        command.add_argument("--leituras", type=Path, default=None,
                             help="Pasta das leituras por documento (padrão: <data>/[leitura].diretorio); pacote já lido ali não vai de novo ao modelo")
    commands.choices["run"].add_argument("--workers", type=int, default=None, help="Chamadas simultâneas; sem esta opção vale [ai_runner].workers")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse(argv)
    settings = load_runner_settings(args.config) if args.config.exists() else DEFAULT_RUNNER_SETTINGS
    model, effort = args.model or settings.model, args.effort or settings.effort
    if args.command == "pending":
        todo = packs_to_answer(read_jsonl(args.packs), read_jsonl(args.answers), set(args.variable), args.limit, readings_root=_readings_root(args),
                               model=model, effort=effort)
        by_variable: dict[str, int] = {}
        for pack in todo:
            by_variable[str(pack["variable"])] = by_variable.get(str(pack["variable"]), 0) + 1
        print(json.dumps({"pendentes": len(todo), "por_variavel": by_variable}, ensure_ascii=False, indent=2))
        return 0
    try:
        record = run_packs(args.packs, args.answers, model=model, effort=effort,
                           workers=args.workers or settings.workers, limit=args.limit, variables=set(args.variable), readings_root=_readings_root(args))
    except ValueError as exc:
        print(json.dumps({"erro": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return 0 if record["metrics"]["parou_por"] == "concluido" else 2  # type: ignore[index]


def _readings_root(args: argparse.Namespace) -> Path | None:
    if args.leituras is not None:
        return args.leituras
    if not args.config.exists():
        return None
    return load_reading_settings(args.config).readings_root(load_config(args.config).paths.data)


if __name__ == "__main__":
    sys.exit(main())
