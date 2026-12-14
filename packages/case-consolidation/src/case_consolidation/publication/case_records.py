"""The rows of ``cases`` and ``case_tags`` (what the case table shows, the names a filter matches) and the dossier of each
case (documents and timeline), compressed, for its own file.

The dossier is read as four streams sorted by case (documents, movements, stages, events) and merged case by case, so a base
with millions of movements is published without holding them in memory.
"""

import json
import sqlite3
import zlib
from collections.abc import Iterator
from itertools import groupby

from case_consolidation.publication.snapshot import ECONOMIC_ADVICE, REPRESENTATION, PublishedCase
from case_consolidation.publication.text import redact_movement, search_text

CATEGORY_LABELS = {
    "peca_inicial": "Peça inicial", "manifestacao_das_partes": "Manifestação das partes", "parecer": "Parecer", "parecer_economico": "Parecer econômico",
    "nota_tecnica": "Nota técnica", "decisao": "Decisão", "acordo": "Acordo", "despacho": "Despacho", "diligencia": "Diligência / Ofício",
    "reuniao": "Reunião", "publicacao": "Publicação", "certidao": "Certidão", "representacao_processual": "Representação processual",
    "expediente": "Expediente", "nao_classificado": "Não classificado",
}
DOSSIER_FOLDER = "dossies"
_TAG_KINDS = (("setor", "sectors"), ("escritorio", REPRESENTATION), ("consultoria", ECONOMIC_ADVICE))
_COMPRESSION_LEVEL = 9


def case_row(case: PublishedCase) -> tuple:
    """(number, year, search, classe, rito, situacao, status, declarado_complexo, com_parecer_economico, tem_terceiro_interessado, dee, record)."""
    record = case_record(case)
    search = search_text(case.number, *record["partes"], *record["escritorios"], *record["consultorias"])
    return (case.number, case.row["ano"], search, record["classe"], record["rito"], case.row["situacao"], record["status"], record["declarado_complexo"],
            record["com_parecer_economico"], None, case.row["dee"], _json(record))


def case_record(case: PublishedCase) -> dict:
    row = case.row
    consultancies = case.entities(ECONOMIC_ADVICE)
    return {
        "processo": case.number, "classe": (row["classe"] or "").lower(), "rito": row["rito"] or "", "ano": row["ano"], "data_autuacao": row["data_autuacao"],
        "partes": case.parties, "escritorios": case.entities(REPRESENTATION), "consultorias": consultancies, "setores": case.sectors,
        "status": row["status"], "situacao": row["situacao"], "situacao_base": row["situacao_basis"], "data_encerramento": row["data_encerramento"] or None,
        "data_decisao": row["data_decisao"], "resultado": row["resultado"], "duracao_dias": row["duracao_dias"],
        "status_prazo": None, "no_prazo": None, "tem_terceiro_interessado": None, "resumo": None,
        "declarado_complexo": row["declarado_complexo"], "com_parecer_economico": 1 if consultancies else None, "dee": bool(row["dee"]),
        "processo_url": row["processo_url"], "indexed_documents": row["documentos_listados"], "n_documentos": row["n_documentos"],
        "documentos_baixados": row["documentos_baixados"], "checked_at": row["checked_at"] or None,
        "ultimo_andamento_em": row["ultimo_andamento_em"] or None, "ultimo_andamento_unidade": row["ultimo_andamento_unidade"] or None,
        "dossie": dossier_file(case),
    }


def dossier_file(case: PublishedCase) -> str:
    """Relative to the database: the dashboard fetches it from beside the file it downloaded."""
    return f"{DOSSIER_FOLDER}/{case.row['id_case']}.bin"


def tag_rows(case: PublishedCase) -> Iterator[tuple[str, str, str]]:
    for kind, source in _TAG_KINDS:
        names = case.sectors if source == "sectors" else case.entities(source)
        for name in dict.fromkeys(names):
            yield kind, name, case.number


def dossiers(consolidated: sqlite3.Connection, cases: list[PublishedCase]) -> Iterator[tuple[str, bytes]]:
    """(file name, compressed dossier) for each case; ``cases`` sorted by number, as the four streams are."""
    streams = {name: _grouped(consolidated.execute(sql)) for name, sql in _DOSSIER_SQL.items()}
    pending = {name: next(stream, None) for name, stream in streams.items()}
    for case in cases:
        found = {}
        for name, stream in streams.items():
            while pending[name] is not None and pending[name][0] < case.number:
                pending[name] = next(stream, None)
            found[name] = pending[name][1] if pending[name] is not None and pending[name][0] == case.number else []
        dossier = {"documentos": [_document(r) for r in found["documentos"]], "andamentos": [_movement(r) for r in found["andamentos"]],
                   "etapas": [_stage(r) for r in found["etapas"]], "eventos": [_event(r) for r in found["eventos"]]}
        yield dossier_file(case).rsplit("/", 1)[1], _compressed(dossier)


_DOSSIER_SQL = {
    "documentos": "SELECT processo, sei, titulo, tipo, categoria, data, unidade, papel_do_autor, situacao_do_texto, documento_url FROM painel_documento ORDER BY processo, data, sei",
    "andamentos": "SELECT processo, data, unidade, unidade_nome, categoria, descricao, id_sei_document FROM painel_andamento ORDER BY processo, data DESC, ordem DESC",
    "etapas": "SELECT processo, ordem, etapa, orgao, descricao, alcancada_em, base, id_sei_document, unidade FROM painel_etapa ORDER BY processo, ordem",
    "eventos": "SELECT processo, tipo, data, atributo, valor, id_sei_document, pagina, trecho, forca_da_prova FROM painel_evento ORDER BY processo, data, tipo",
}


def _grouped(cursor: sqlite3.Cursor) -> Iterator[tuple[str, list]]:
    for number, rows in groupby(cursor, key=lambda row: row[0]):
        yield number, list(rows)


def _document(r: tuple) -> dict:
    return {"sei": r[1], "titulo": r[2], "tipo": r[3], "category": CATEGORY_LABELS.get(r[4], r[4]), "data": r[5], "unidade": r[6], "papel_do_autor": r[7],
            "situacao_do_texto": r[8], "url": r[9]}


def _movement(r: tuple) -> dict:
    return {"data": r[1], "unidade": r[2], "unidade_nome": r[3], "categoria": r[4], "descricao": redact_movement(r[5]), "sei": r[6] or None}


def _stage(r: tuple) -> dict:
    """A stage is reached (with the date and the proof) or has no record: never "current", "next" or "pending" (P-24)."""
    reached = r[5] is not None
    return {"ordem": r[1], "title": r[2], "orgao": r[3], "desc": r[4], "date": r[5], "status": "alcancada" if reached else "sem_registro",
            "base": r[6], "unit": r[8] or None, "docs": [f"SEI {r[7]}"] if reached and r[7] else []}


def _event(r: tuple) -> dict:
    return {"tipo": r[1], "data": r[2], "atributo": r[3], "valor": r[4], "sei": r[5] or None, "pagina": r[6], "trecho": r[7], "forca": r[8]}


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _compressed(value: object) -> bytes:
    return zlib.compress(_json(value).encode("utf-8"), _COMPRESSION_LEVEL)
