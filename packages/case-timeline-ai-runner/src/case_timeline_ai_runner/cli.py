"""Command line: run the exported packs through the model and write the answers file. Then: case-timeline-ai-filler import-answers."""

import argparse
import json
import sys
from pathlib import Path

from case_timeline_ai_runner.model_call import DEFAULT_MODEL
from case_timeline_ai_runner.run import pending_packs, read_jsonl, run_packs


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
    run = commands.choices["run"]
    run.add_argument("--model", default=DEFAULT_MODEL, help=f"Modelo (padrão: {DEFAULT_MODEL}, o mais barato)")
    run.add_argument("--workers", type=int, default=3, help="Chamadas simultâneas")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse(argv)
    if args.command == "pending":
        todo = pending_packs(read_jsonl(args.packs), read_jsonl(args.answers), set(args.variable), args.limit)
        by_variable: dict[str, int] = {}
        for pack in todo:
            by_variable[str(pack["variable"])] = by_variable.get(str(pack["variable"]), 0) + 1
        print(json.dumps({"pendentes": len(todo), "por_variavel": by_variable}, ensure_ascii=False, indent=2))
        return 0
    record = run_packs(args.packs, args.answers, model=args.model, workers=args.workers, limit=args.limit, variables=set(args.variable))
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return 0 if record["metrics"]["parou_por"] == "concluido" else 2  # type: ignore[index]


if __name__ == "__main__":
    sys.exit(main())
