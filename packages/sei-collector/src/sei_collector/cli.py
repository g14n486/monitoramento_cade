"""CLI entry point for sei-collector."""

import argparse
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from uuid import uuid4

from cade_case_store.identifiers import format_process_number


@dataclass(frozen=True, slots=True)
class CliCommand:
    command: str
    config_path: Path
    run_id: str
    case_number: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    case_type: str | None = None
    interested: str = ""
    unit: str = ""
    revisit: bool = False
    pending: bool = False
    all_documents: bool = False


def parse_cli_args(argv: list[str] | None = None) -> CliCommand:
    """Parse and validate CLI arguments into an immutable CliCommand."""
    parser = argparse.ArgumentParser(prog="sei-collector", description="Coleta pública do SEI/Cade")
    subparsers = parser.add_subparsers(dest="command", required=True)
    for name, help_text in (
        ("discover", "Listar processos no SEI e coletar páginas de caso"),
        ("collect", "Coletar páginas de caso e baixar documentos públicos do SEI"),
        ("cases", "Consultar e filtrar os processos da base única"),
        ("reparse", "Reler as páginas de caso do cache em disco, sem acessar a rede"),
        ("resume-source", "Liberar a fonte SEI após revisar bloqueio"),
    ):
        sub = subparsers.add_parser(name, help=help_text)
        sub.add_argument("--config", type=Path, default=Path("config.toml"))
        if name in {"discover", "collect"}:
            sub.add_argument("--pending", action="store_true", help="Só processos já conhecidos com página ou peças pendentes (sem pesquisar)")
        if name in {"discover", "collect", "cases"}:
            sub.add_argument("--from", dest="start_date", type=date.fromisoformat)
            sub.add_argument("--to", dest="end_date", type=date.fromisoformat)
            sub.add_argument("--type", dest="case_type", help="Código ou trecho do nome do tipo")
        if name == "cases":
            sub.add_argument("--interested", default="", help="Nome ou trecho do interessado")
            sub.add_argument("--unit", default="", help="Unidade")
        if name in {"collect", "reparse"}:
            sub.add_argument("case_number", nargs="?", type=format_process_number, help="Número do processo")
            sub.add_argument("--case", dest="case_flag", type=format_process_number, help=argparse.SUPPRESS)
        if name in {"discover", "collect"}:
            sub.add_argument("--revisit", action="store_true", help="Ignorar cache fresco: buscar de novo janelas assentadas e revalidar documentos")
        if name == "collect":
            sub.add_argument(
                "--all-documents", action="store_true",
                help="Baixar também os tipos de peça de collection.skip_document_types (que a linha do tempo não lê)",
            )

    parsed = parser.parse_args(argv)
    case_number = getattr(parsed, "case_flag", None) or getattr(parsed, "case_number", None)
    start_date = getattr(parsed, "start_date", None)
    end_date = getattr(parsed, "end_date", None)
    case_type = getattr(parsed, "case_type", None)

    if parsed.command in {"discover", "collect"}:
        if case_number and (start_date or end_date or case_type):
            parser.error("Informe o número do processo ou os filtros de período e tipo.")
        if parsed.pending and (case_number or start_date or end_date):
            parser.error("--pending não combina com número de processo nem com período.")
        if bool(start_date) != bool(end_date):
            parser.error("Informe --from e --to juntos.")
        if start_date and end_date and start_date > end_date:
            parser.error("--from deve ser anterior ou igual a --to.")

    return CliCommand(
        command=parsed.command,
        config_path=parsed.config,
        run_id=uuid4().hex,
        case_number=case_number,
        start_date=start_date,
        end_date=end_date,
        case_type=case_type,
        interested=getattr(parsed, "interested", ""),
        unit=getattr(parsed, "unit", ""),
        revisit=getattr(parsed, "revisit", False),
        pending=getattr(parsed, "pending", False),
        all_documents=getattr(parsed, "all_documents", False),
    )


def main(argv: list[str] | None = None) -> int:
    from sei_collector.commands import execute_cli_command

    command = parse_cli_args(argv)
    return execute_cli_command(command)


if __name__ == "__main__":
    sys.exit(main())
