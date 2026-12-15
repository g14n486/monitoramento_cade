"""The rows of ``tela_caso`` and ``tela_caso_nome``: what the case table shows and the names a filter matches."""

import json
from collections.abc import Iterator

from case_consolidation.screen.snapshot import ECONOMIC_ADVICE, REPRESENTATION, ScreenCase
from case_consolidation.screen.text import search_text

_NAME_KINDS = (("setor", "sectors"), ("escritorio", REPRESENTATION), ("consultoria", ECONOMIC_ADVICE))


def case_row(case: ScreenCase) -> tuple:
    """(processo, ano, busca, classe, rito, situacao, status, declarado_complexo, com_parecer_economico, tem_terceiro_interessado, dee, registro)."""
    record = case_record(case)
    search = search_text(case.number, *record["partes"], *record["escritorios"], *record["consultorias"])
    return (case.number, case.row["ano"], search, record["classe"], record["rito"], case.row["situacao"], record["status"], record["declarado_complexo"],
            record["com_parecer_economico"], None, case.row["dee"], json.dumps(record, ensure_ascii=False, separators=(",", ":")))


def case_record(case: ScreenCase) -> dict:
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
    }


def name_rows(case: ScreenCase) -> Iterator[tuple[str, str, str]]:
    """(tipo, nome, processo) for each sector, law firm and consultancy of the case, once each."""
    for kind, source in _NAME_KINDS:
        names = case.sectors if source == "sectors" else case.entities(source)
        for name in dict.fromkeys(names):
            yield kind, name, case.number
