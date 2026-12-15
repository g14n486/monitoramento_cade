"""Many run records in, one report out: what the whole flow cost, what it yielded and where it is stuck. Pure functions over the records."""

import collections
from collections.abc import Sequence

from case_timeline_ai_filler.reports.usage_report import NOTICE


def consolidate_runs(records: Sequence[dict[str, object]]) -> dict[str, object]:
    if not records:
        raise ValueError("Nenhum registro de execução para consolidar.")
    exports = [r for r in records if r["command"] == "export-packs"]
    imports = [r for r in records if r["command"] == "import-answers"]
    answers = _answers(imports)
    variables = _by_variable(exports, imports)
    return {
        "aviso": NOTICE, "execucoes": len(records), "processos": sorted({c for r in records for c in r["scope"]["cases"]}),  # type: ignore[index]
        "periodo": {"inicio": min(str(r["started_at"]) for r in records), "fim": max(str(r["started_at"]) for r in records)},
        "modelos": sorted({str(r["model"]) for r in imports if r["model"]}),
        "exportacao": {"pacotes": sum(r["metrics"]["total"]["pacotes"] for r in exports),  # type: ignore[index]
                       "tokens_estimados_de_entrada": sum(r["metrics"]["total"]["tokens_estimados_de_entrada"] for r in exports),  # type: ignore[index]
                       "segundos_para_montar": round(sum(r["seconds"] for r in exports), 2)},  # type: ignore[misc]
        "respostas": answers, "por_variavel": variables, "gargalos": _bottlenecks(exports, variables),
    }


def _answers(imports: Sequence[dict[str, object]]) -> dict[str, object]:
    metrics = [r["metrics"] for r in imports]
    by_status: collections.Counter[str] = collections.Counter()
    for m in metrics:
        by_status.update(m["por_status"])  # type: ignore[arg-type]
    total, valid = sum(by_status.values()), by_status.get("valida", 0)
    tokens_in = sum(m["tokens_estimados_de_entrada"] for m in metrics)  # type: ignore[misc]
    tokens_out = sum(m["tokens_estimados_de_saida"] for m in metrics)  # type: ignore[misc]
    return {"total": total, "por_status": dict(by_status), "rendimento": round(valid / total, 2) if total else None,
            "tokens_estimados_de_entrada": tokens_in, "tokens_estimados_de_saida": tokens_out,
            "tokens_estimados_por_resposta_valida": (tokens_in + tokens_out) // valid if valid else None}


def _by_variable(exports: Sequence[dict[str, object]], imports: Sequence[dict[str, object]]) -> list[dict[str, object]]:
    rows: dict[str, dict[str, int]] = collections.defaultdict(lambda: collections.Counter())  # type: ignore[arg-type]
    for record in exports:
        for row in record["metrics"]["por_variavel"]:  # type: ignore[index]
            rows[row["variavel"]].update(pacotes=row["pacotes"], tokens_estimados=row["tokens_estimados"])
    for record in imports:
        for row in record["metrics"]["por_variavel"]:  # type: ignore[index]
            rows[row["variavel"]].update(respostas=row["respostas"], validas=row["validas"], sem_resposta=row["sem_resposta"])
    return [{"variavel": name, "pacotes": c["pacotes"], "tokens_estimados": c["tokens_estimados"], "respostas": c["respostas"], "validas": c["validas"],
             "sem_resposta": c["sem_resposta"], "rendimento": round(c["validas"] / c["respostas"], 2) if c["respostas"] else None}
            for name, c in sorted(rows.items())]


def _bottlenecks(exports: Sequence[dict[str, object]], variables: list[dict[str, object]]) -> list[dict[str, object]]:
    merged: dict[str, dict[str, object]] = {}
    for record in exports:
        for item in record["metrics"]["gargalos"]:  # type: ignore[index]
            entry = merged.setdefault(item["causa"], {**item, "linhas_afetadas": 0})
            entry["linhas_afetadas"] += item["linhas_afetadas"]  # type: ignore[operator]
    wasted = [{"causa": f"variavel_sem_resposta_valida:{v['variavel']}", "etapa": "seleção de documentos", "linhas_afetadas": v["respostas"],
               "acao": f"{v['respostas']} respostas e nenhuma válida (~{v['tokens_estimados']} tokens de entrada): os documentos escolhidos não afirmam o fato; "
                       "refinar quais documentos entram (ou confiar na regra de texto) antes de gastar mais"}
              for v in variables if v["respostas"] and not v["validas"]]
    return list(merged.values()) + wasted
