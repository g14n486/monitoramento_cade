"""The ``extract`` and ``mostrar`` commands: keep text and positions of every downloaded file, and show where a passage is.

Both read the base only. ``extract`` writes to the text store (``<data>/textos``), nothing else.
"""

import argparse
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

from run_toolkit.config import AppConfig
from case_timeline_builder.extraction.document_proof import FOUND, NO_TEXT_LAYER, NOT_A_PDF, PAGE_OUT_OF_RANGE, locate_passage
from case_timeline_builder.extraction.document_text import read_document_text
from case_timeline_builder.extraction.text_positions import read_text_runs
from case_timeline_builder.extraction.text_store import text_store_of
from case_timeline_builder.storage.read_only_base import open_read_only

_FILES_SQL = """
SELECT p.current_file_path, p.current_file_format, p.current_file_sha256 FROM case_protocols p JOIN cases c USING (case_id)
WHERE p.current_file_path <> '' AND p.current_file_format IN ('pdf', 'html') AND (? = '' OR c.formatted_number = ?)
GROUP BY p.current_file_sha256 ORDER BY p.current_file_path
"""
_FILE_OF_REF_SQL = """
SELECT current_file_path, current_file_format FROM case_protocols
WHERE 'protocol:' || sei_document_id = ? AND current_file_path <> '' LIMIT 1
"""
_RECORDED_PASSAGES_SQL = """
SELECT 'participacao', p.document_ref, p.page, p.matched_text, f.current_file_path, f.current_file_format FROM case_timeline_participations p
JOIN case_protocols f ON f.case_id = p.case_id AND 'protocol:' || f.sei_document_id = p.document_ref WHERE f.current_file_path <> ''
UNION ALL
SELECT 'observacao:' || o.kind, o.document_ref, o.page, o.matched_text, f.current_file_path, f.current_file_format FROM case_timeline_observations o
JOIN case_protocols f ON f.case_id = o.case_id AND 'protocol:' || f.sei_document_id = o.document_ref WHERE f.current_file_path <> ''
"""
_NOT_A_PDF_PAGE = (NOT_A_PDF, NO_TEXT_LAYER, PAGE_OUT_OF_RANGE)

def add_proof_commands(commands: argparse._SubParsersAction) -> list[argparse.ArgumentParser]:
    extract = commands.add_parser("extract", help="Guardar o texto e as posições de toda peça baixada em <data>/textos (só lê a base)")
    extract.add_argument("case_number", nargs="?", default="", help="Número do processo (padrão: todos)")
    show = commands.add_parser("mostrar", help="Onde está um trecho na página do arquivo (caixa em pontos, a partir do canto superior esquerdo)")
    show.add_argument("source_ref", nargs="?", default="", help="Peça, ex.: protocol:1859894")
    show.add_argument("--pagina", type=int, default=1)
    show.add_argument("--trecho", default="", help="Texto exato, como em matched_text")
    show.add_argument("--ocorrencia", type=int, default=1, help="Qual ocorrência na página (padrão: a primeira)")
    show.add_argument("--conferir", action="store_true", help="Em vez de um trecho, conferir todos os trechos gravados (participações e observações)")
    return [extract, show]

def run_proof_command(args: argparse.Namespace, config: AppConfig) -> dict[str, object]:
    if args.command == "extract":
        return _extract(args.case_number, config)
    if args.conferir:
        return _check_recorded_passages(config)
    if not args.source_ref or not args.trecho:
        raise ValueError("mostrar exige a peça (ex.: protocol:1859894) e --trecho, ou --conferir.")
    return _show(args, config)

def _extract(case_number: str, config: AppConfig) -> dict[str, object]:
    store = text_store_of(config.paths)
    statuses, with_positions = Counter(), 0
    with closing(open_read_only(_database(config), ("cases", "case_protocols"))) as connection:
        files = connection.execute(_FILES_SQL, (case_number, case_number)).fetchall()
    for path, file_format, sha256 in files:
        statuses[read_document_text(config.paths.data / path, file_format, sha256, store).status] += 1
        with_positions += bool(read_text_runs(config.paths.data / path, file_format, sha256, store))
    size = sum(f.stat().st_size for f in store.directory.glob("*")) if store.directory.is_dir() else 0
    return {"documentos": len(files), "textos": dict(statuses), "com_posicoes": with_positions, "deposito": str(store.directory),
            "tamanho_mib": round(size / 2**20, 1)}

def _show(args: argparse.Namespace, config: AppConfig) -> dict[str, object]:
    with closing(open_read_only(_database(config), ("case_protocols",))) as connection:
        found = connection.execute(_FILE_OF_REF_SQL, (args.source_ref,)).fetchone()
    if found is None:
        raise ValueError(f"{args.source_ref}: peça sem arquivo baixado.")
    path, file_format = found
    proof = locate_passage(config.paths.data / path, file_format, args.pagina, args.trecho, args.ocorrencia)
    return {"peca": args.source_ref, "arquivo": str(config.paths.data / path), "pagina": proof.page, "trecho": args.trecho,
            "situacao": proof.status, "caixas": [list(box) for box in proof.boxes], "tamanho_da_pagina": list(proof.page_size)}

def _check_recorded_passages(config: AppConfig) -> dict[str, object]:
    """Criterion (c) of phase 1: the share of recorded passages, in PDFs with a text layer, that resolve to a box."""
    tables = ("case_protocols", "case_timeline_participations", "case_timeline_observations")
    with closing(open_read_only(_database(config), tables)) as connection:
        rows = connection.execute(_RECORDED_PASSAGES_SQL).fetchall()
    by_origin: dict[str, Counter] = defaultdict(Counter)
    for origin, _ref, page, passage, path, file_format in rows:
        by_origin[origin][locate_passage(config.paths.data / path, file_format, page, passage).status] += 1
    statuses = sum(by_origin.values(), Counter())
    searched = sum(n for status, n in statuses.items() if status not in _NOT_A_PDF_PAGE)
    return {"por_origem": {origin: dict(counts) for origin, counts in sorted(by_origin.items())},
            "pdf_com_camada_de_texto": {"trechos": searched, "encontrados": statuses[FOUND],
                                        "fracao": round(statuses[FOUND] / searched, 3) if searched else None}}

def _database(config: AppConfig) -> Path:
    return config.paths.data / "cade.sqlite3"

