"""Report sections about who acts in the cases: consultancies (economic advice for a party), law firms (representation),
requesters, sectors and meetings. Each count is of cases of the collected base where a document proves the participation."""

from collections import Counter, defaultdict

from case_consolidation.publication.snapshot import ECONOMIC_ADVICE, REPRESENTATION, Meeting, PublishedCase

ALL = "todos__todos"
ALL_FIRMS = "todos__todos__todos"


def actor_sections(cases: list[PublishedCase], meetings: list[Meeting]) -> dict[str, dict]:
    advised = [c for c in cases if c.entities(ECONOMIC_ADVICE)]
    return {
        "atuacao_filtros": {ALL: {"anual": _advice_by_year(cases)}},
        "indicadores_atuacao_consultoria": _consultancy_indicators(cases, meetings),
        "casos": {c.number: _advised_case(c) for c in advised},
        "escritorios_serie": {"todos": _series(cases, lambda c: c.entities(REPRESENTATION), counts=True)},
        "cnae": {"ac_todos": {"linhas": [{"setor": s, "n": n} for s, n in Counter(s for c in cases for s in c.sectors).most_common()]}},
        "cnae_serie": {"todos": _series([c for c in cases if c.sectors], lambda c: c.sectors, counts=False)},
        "matriz_req_esc": _requesters_by_firm(cases),
        "top_requerentes": _top_requesters(cases),
        "reunioes": _meetings(meetings, {c.number: c for c in cases}),
        "bancas_filtros": {ALL_FIRMS: {"linhas": _firms(cases)}},
        "matriz_bancas_filtros": {ALL_FIRMS: _firm_consultancy_matrix(cases)},
    }


def _advice_by_year(cases: list[PublishedCase]) -> dict:
    years: dict[str, list[PublishedCase]] = defaultdict(list)
    for case in cases:
        if case.entities(ECONOMIC_ADVICE):
            years[case.year].append(case)
    return {year: {"n_processos": len(group), "atores": _ranked(Counter(a for c in group for a in c.entities(ECONOMIC_ADVICE)), "ator")}
            for year, group in sorted(years.items())}


def _consultancy_indicators(cases: list[PublishedCase], meetings: list[Meeting]) -> dict:
    documents = Counter()
    for case in cases:
        for p in case.participations:
            if p.relation == ECONOMIC_ADVICE:
                documents[p.entity] += p.documents
    in_meetings = Counter(name for m in meetings for name in m.consultancies)
    rows = [{"consultoria": n, "tipo": "Documento", "valor": v} for n, v in sorted(documents.items())]
    rows += [{"consultoria": n, "tipo": "Reunião", "valor": v} for n, v in sorted(in_meetings.items())]
    return {str(i): row for i, row in enumerate(rows)}


def _advised_case(case: PublishedCase) -> dict:
    entities = [{"ator": p.entity, "data_primeiro_registro": p.first_date, "data_ultimo_registro": p.last_date, "regra": p.relation}
                for p in case.participations if p.relation == ECONOMIC_ADVICE]
    return {"processo": case.number, "data_autuacao": case.row["data_autuacao"], "classe": (case.row["classe"] or "").lower(), "rito": case.row["rito"],
            "requerentes": case.requesters or case.parties, "entidades": entities, "atores": case.entities(ECONOMIC_ADVICE), "cnaes": case.sectors,
            "duracao_dias": case.row["duracao_dias"], "declarado_complexo": case.row["declarado_complexo"]}


def _series(cases: list[PublishedCase], names_of, *, counts: bool) -> dict:
    """bases: cases per year; series: per name and year, the number of cases ({"n": ...}) or the share of the year's cases."""
    bases = Counter(c.year for c in cases)
    per_name: dict[str, Counter] = defaultdict(Counter)
    for case in cases:
        for name in set(names_of(case)):
            per_name[name][case.year] += 1
    if counts:
        series = {name: {year: {"n": n} for year, n in sorted(years.items())} for name, years in sorted(per_name.items())}
    else:
        series = {name: {year: n / bases[year] for year, n in sorted(years.items())} for name, years in sorted(per_name.items())}
    return {"bases": dict(sorted(bases.items())), "series": series}


def _firms_of_party(case: PublishedCase, party: str) -> set[str]:
    return {p.entity for p in case.participations if p.relation == REPRESENTATION and p.party == party}


def _requesters_by_firm(cases: list[PublishedCase]) -> dict:
    years: dict[str, dict[str, Counter]] = defaultdict(lambda: defaultdict(Counter))
    acs: dict[str, Counter] = defaultdict(Counter)
    for case in cases:
        if not case.class_key.startswith("ac"):
            continue
        for requester in case.requesters:
            acs[case.year][requester] += 1
            for firm in _firms_of_party(case, requester):
                years[case.year][requester][firm] += 1
    matrix = {}
    for year in sorted(acs):
        firms = sorted({f for cells in years[year].values() for f in cells})
        matrix[year] = {"colunas": firms, "linhas": [{"requerente": r, "n_acs": n, "celulas": [years[year][r][f] for f in firms]}
                                                     for r, n in acs[year].most_common()]}
    return matrix


def _top_requesters(cases: list[PublishedCase]) -> dict:
    years: dict[str, dict[str, Counter]] = defaultdict(lambda: defaultdict(Counter))
    for case in cases:
        if case.class_key.startswith("ac"):
            for requester in case.requesters:
                years[case.year][requester]["n"] += 1
                years[case.year][requester]["sumarios"] += case.class_key == "ac_sumario"
                years[case.year][requester]["ordinarios"] += case.class_key == "ac_ordinario"
    return {year: [{"requerente": r, "n": c["n"], "sumarios": c["sumarios"], "ordinarios": c["ordinarios"]}
                   for r, c in sorted(found.items(), key=lambda item: (-item[1]["n"], item[0]))] for year, found in sorted(years.items())}


def _meetings(meetings: list[Meeting], cases: dict[str, PublishedCase]) -> dict:
    """The process link is not repeated in each meeting (it was a third of the file): the dashboard takes it from the case."""
    documents = [{"processo": m.number, "data": m.date, "titulo": m.title, "sei": m.sei, "consultorias": list(m.consultancies), "escritorios": list(m.firms),
                  "participantes": [], "parte_interessada": "", "status_leitura": "legivel" if m.text_status == "ok" else "revisao",
                  "documento_url": m.url, "classe": (cases[m.number].row["classe"] or "").lower(),
                  "ano_evento": int(m.date[:4]) if m.date else None} for m in meetings]
    return {"documentos": documents,
            "indicadores": {"documentos": len(meetings), "processos": len({m.number for m in meetings}), "participantes_identificados": None,
                            "organizacoes_identificadas": len({n for m in meetings for n in (*m.consultancies, *m.firms)})}}


def _firms(cases: list[PublishedCase]) -> list[dict]:
    portfolio, with_advice = Counter(), Counter()
    for case in cases:
        for firm in case.entities(REPRESENTATION):
            portfolio[firm] += 1
            with_advice[firm] += bool(case.entities(ECONOMIC_ADVICE))
    return [{"escritorio": f, "processos": n, "com_parecer": with_advice[f], "taxa_parecer": with_advice[f] / n} for f, n in _by_count(portfolio)]


def _firm_consultancy_matrix(cases: list[PublishedCase]) -> dict:
    consultancies = [name for name, _ in _by_count(Counter(a for c in cases for a in c.entities(ECONOMIC_ADVICE)))]
    together, same_side = defaultdict(Counter), defaultdict(Counter)
    for case in cases:
        advised_parties = defaultdict(set)
        for p in case.participations:
            if p.relation == ECONOMIC_ADVICE:
                advised_parties[p.entity].add(p.party)
        for firm in case.entities(REPRESENTATION):
            firm_parties = {p.party for p in case.participations if p.relation == REPRESENTATION and p.entity == firm}
            for consultancy, parties in advised_parties.items():
                together[firm][consultancy] += 1
                same_side[firm][consultancy] += bool(parties & firm_parties)
    firms = [f for f, _ in _by_count(Counter({f: sum(c.values()) for f, c in together.items()}))]
    return {"atores": consultancies, "linhas": [{"escritorio": f, "celulas": [together[f][a] for a in consultancies],
                                                 "mesmo_lado": [same_side[f][a] for a in consultancies]} for f in firms]}


def _ranked(counts: Counter, key: str) -> list[dict]:
    return [{key: name, "n": n} for name, n in _by_count(counts)]


def _by_count(counts: Counter) -> list[tuple[str, int]]:
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))
