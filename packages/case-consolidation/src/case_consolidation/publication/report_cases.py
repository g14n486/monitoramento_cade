"""Report sections about the cases themselves: how many, when, of which class, in what situation, how long they took.

Every count is of the collected base, not of all the cases of the CADE (the universe is unknown until the search by period
runs): ``metodologia_contagem`` says so in the file. A duration exists only for a case whose closing is proven; no deadline
rate is given (the legal deadline and its suspensions are not computed).
"""

from collections import Counter, defaultdict
from statistics import mean, median

from case_consolidation.publication.snapshot import PublishedCase

DURATION_SEGMENTS = {
    "todos_todos": lambda c: True,
    "todos_ac_sumario": lambda c: c.class_key == "ac_sumario",
    "todos_ac_ordinario": lambda c: c.class_key == "ac_ordinario",
    "todos_ac_complexo": lambda c: c.class_key == "ac_ordinario" and c.row["declarado_complexo"] == 1,
    "todos_ac_nao_complexo": lambda c: c.class_key == "ac_ordinario" and c.row["declarado_complexo"] is None,
    "todos_ac_consultoria": lambda c: c.class_key.startswith("ac") and bool(c.entities("assessoria_economica")),
    "todos_ia": lambda c: c.class_key == "ia",
    "todos_pa": lambda c: c.class_key == "pa",
}
MIN_GROUP_FOR_FACTOR = 5  # a difference of means between groups smaller than this says nothing
_CLASS_COUNTS = ("ac_sumario", "ac_ordinario", "ia", "pa")
METHOD = {
    "universo": "Contagens da base coletada, não do universo de processos do CADE: a busca por período ainda não rodou.",
    "situacao": "Encerrado só com trânsito em julgado ou arquivamento provados; em tramitação com fase aberta ou instrução da SG encerrada; "
                "sem_prova quando nada prova nenhum dos dois.",
    "prazos": "Duração da autuação ao encerramento provado. Prazo legal e tempestividade não são calculados (faltam as suspensões).",
    "atuacao": "Consultoria conta no processo em que um documento a liga a uma parte (assessoria econômica). Participação percentual é "
               "sobre os processos da base com parecer, não sobre o mercado.",
    "setores": "Setor é o declarado no edital (seção CNAE). Os CNAEs das partes não entram.",
    "terceiros": "Terceiro interessado não tem fonte ainda: os campos ficam nulos.",
}


def case_sections(cases: list[PublishedCase], extracted_on: str) -> dict[str, dict]:
    return {
        "base": {"processos": len(cases), "linhas": sum(c.row["documentos_listados"] for c in cases), "data_extracao": extracted_on},
        "meses": _by_month(cases),
        "universo": _by_year_and_class(cases),
        "situacao_classe": _situation_by_class(cases),
        "complexos": {c.number: {"processo": c.number, "ano": c.row["ano"]} for c in cases if c.row["declarado_complexo"] == 1},
        "dee": _dee(cases),
        "natureza": _nature_shares(cases),
        "natureza_n": dict(sorted(Counter(c.year for c in cases if c.row.get("natureza")).items())),
        "prazos_analise": _durations(cases),
        "metodologia_contagem": METHOD,
    }


def _by_month(cases: list[PublishedCase]) -> dict:
    months = Counter((c.row["data_autuacao"] or "")[:7] for c in cases if c.row["data_autuacao"])
    return {month: {"mes": month, "total": total} for month, total in sorted(months.items())}


def _by_year_and_class(cases: list[PublishedCase]) -> dict:
    years: dict[str, Counter] = defaultdict(Counter)
    for case in cases:
        counts = years[case.year]
        counts["total"] += 1
        counts[case.class_key if case.class_key in _CLASS_COUNTS else "outros"] += 1
        counts["complexos"] += case.row["declarado_complexo"] == 1
    return {year: {"total": c["total"], **{key: c[key] for key in _CLASS_COUNTS}, "complexos": c["complexos"], "outros": c["outros"]}
            for year, c in sorted(years.items())}


def _situation_by_class(cases: list[PublishedCase]) -> dict:
    years: dict[str, dict[str, Counter]] = defaultdict(lambda: defaultdict(Counter))
    for case in cases:
        years[case.year][case.class_key][case.row["situacao"] or "sem_prova"] += 1
    return {year: {key: {s: counts[s] for s in ("encerrado", "em_tramitacao", "sem_prova")} for key, counts in sorted(classes.items())}
            for year, classes in sorted(years.items())}


def _dee(cases: list[PublishedCase]) -> dict:
    involved = [c for c in cases if c.row["dee"]]
    return {"processos": [c.number for c in involved], "por_ano": dict(sorted(Counter(c.year for c in involved).items())),
            "indicadores": {"processos": len(involved), "processos_peca_substantiva": sum(1 for c in cases if c.dee_documents),
                            "documentos": sum(c.dee_documents for c in cases)}}


def _nature_shares(cases: list[PublishedCase]) -> dict:
    years: dict[str, Counter] = defaultdict(Counter)
    for case in cases:
        if case.row.get("natureza"):
            years[case.year][case.row["natureza"]] += 1
    return {year: {nature: n / sum(c.values()) for nature, n in c.items()} for year, c in sorted(years.items())}


def _durations(cases: list[PublishedCase]) -> dict:
    indicators = {key: _duration_stats([c for c in cases if belongs(c)]) for key, belongs in DURATION_SEGMENTS.items()}
    ordinary = [c for c in cases if c.class_key == "ac_ordinario"]
    factors = {name: factor for name, factor in (("complexidade", _factor(ordinary, lambda c: c.row["declarado_complexo"] == 1)),
                                                 ("consultoria_economica", _factor(ordinary, lambda c: bool(c.entities("assessoria_economica")))))
               if factor}
    sectors: dict[str, list[PublishedCase]] = defaultdict(list)
    for case in ordinary:
        for sector in case.sectors:
            sectors[sector].append(case)
    by_sector = [{"setor": name, **_duration_stats(group)} for name, group in sorted(sectors.items())]
    return {"indicadores": {k: v for k, v in indicators.items() if v["n_total"]}, "fatores_impacto": factors, "setores_duracao": {"ordinario": by_sector}}


def _duration_stats(group: list[PublishedCase]) -> dict:
    days = sorted(c.row["duracao_dias"] for c in group if c.row["duracao_dias"] is not None)
    stats = {"n_total": len(group), "n_com_decisao": len(days), "n_no_prazo": None, "taxa_no_prazo": None}
    if not days:
        return {**stats, "media_dias": None, "mediana_dias": None, "p25_dias": None, "p75_dias": None, "min_dias": None, "max_dias": None}
    return {**stats, "media_dias": round(mean(days), 1), "mediana_dias": median(days), "p25_dias": _percentile(days, 0.25),
            "p75_dias": _percentile(days, 0.75), "min_dias": days[0], "max_dias": days[-1]}


def _factor(group: list[PublishedCase], has_factor) -> dict | None:
    with_factor = _duration_stats([c for c in group if has_factor(c)])
    without = _duration_stats([c for c in group if not has_factor(c)])
    if min(with_factor["n_com_decisao"], without["n_com_decisao"]) < MIN_GROUP_FOR_FACTOR:
        return None
    return {"com": with_factor, "sem": without, "diff_media_dias": round(with_factor["media_dias"] - without["media_dias"], 1)}


def _percentile(sorted_values: list[int], fraction: float) -> float:
    """Linear between the closest ranks (the default of numpy and of most spreadsheets)."""
    position = (len(sorted_values) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(sorted_values) - 1)
    return round(sorted_values[lower] + (sorted_values[upper] - sorted_values[lower]) * (position - lower), 1)
