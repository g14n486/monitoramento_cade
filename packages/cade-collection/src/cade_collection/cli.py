import argparse
import sys
from datetime import date
from uuid import uuid4
from pathlib import Path

from cade_shared.process_numbers import format_process_number
from .command_execution import execute_command

def arguments(argv):
    parser = argparse.ArgumentParser(prog="cade-monitor", description="Coleta pública do SEI/Cade")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, help_text in [
        ("discover", "Listar os processos pesquisáveis no período"),
        ("collect", "Salvar inventários e peças públicas"),
        ("cases", "Consultar e filtrar os processos do acervo"),
        ("resume-source", "Liberar a fonte após revisar o bloqueio"),
    ]:
        cmd = commands.add_parser(name, help=help_text)
        cmd.add_argument("--config", type=Path, default=Path("config.toml"))
        if name in {"discover", "collect", "cases"}:
            cmd.add_argument("--from", dest="start", type=date.fromisoformat)
            cmd.add_argument("--to", dest="end", type=date.fromisoformat)
            cmd.add_argument("--type", dest="case_type", help="Código ou nome do tipo de processo")
        if name == "cases":
            cmd.add_argument("--interested", default="", help="Nome ou trecho do interessado")
            cmd.add_argument("--unit", default="", help="Unidade")
        if name == "collect":
            cmd.add_argument("case_number", nargs="?", type=format_process_number, help="Número do processo")
            cmd.add_argument("--case", type=format_process_number, help=argparse.SUPPRESS)
            cmd.add_argument("--revisit", action="store_true", help="Revalidar os documentos já baixados")
    args = parser.parse_args(argv)
    if args.command in {"discover", "collect"}:
        if args.command == "collect":
            args.case = args.case or args.case_number
        args.observation_key = uuid4().hex
        if getattr(args, "case", None):
            if args.start or args.end or args.case_type:
                parser.error("Informe o número do processo ou os filtros de período e tipo.")
        else:
            if bool(args.start) != bool(args.end):
                parser.error("Informe --from e --to juntos.")
            if args.start and args.start > args.end:
                parser.error("--from deve ser anterior ou igual a --to.")
    return args


def main(argv=None):
    args = arguments(argv)
    return execute_command(args)


if __name__ == "__main__":
    sys.exit(main())
