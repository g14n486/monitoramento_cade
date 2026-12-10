"""The data a dashboard page needs, read from the dashboard views, shaped like the arrays the reference page (``fix_missing_...html``) holds.

Unknown stays ``None`` (a case without a proven duration has no duration, not zero). Blocks the base cannot fill yet are
listed in ``gaps`` so the page can show them as "sem dados" instead of inventing numbers.
"""

import sqlite3

SEGMENT_LABEL = {"sumario": "AC Sumário", "ordinario": "AC Ordinário"}
STATUS_LABEL = {"aberta": "Em tramitação", "encerrada": "Encerrado"}
NOT_COLLECTED_YET = ("tempestividade", "fatores_de_alongamento", "resultado_da_decisao")  # no source in the base: deadline suspensions, delay factors, decision outcome


def export_dashboard_data(connection: sqlite3.Connection) -> dict[str, object]:
    connection.row_factory = sqlite3.Row
    return {"consultancies": _consultancies(connection), "firms": _firms(connection), "requerentes": _requerentes(connection),
            "cases": _cases(connection), "gaps": _gaps(connection)}


def _gaps(connection: sqlite3.Connection) -> list[str]:
    """A block is a gap while its source is empty; what no stage collects yet is always one."""
    def empty(query: str) -> bool:
        return connection.execute(query).fetchone()[0] == 0
    checks = {"setores": "SELECT COUNT(*) FROM v_dash_case_header WHERE sector_section IS NOT NULL",
              "natureza_da_operacao": "SELECT COUNT(*) FROM case_timeline_case_summary WHERE operation_nature IS NOT NULL",
              "prazos_legais": "SELECT COUNT(*) FROM case_timeline_legal_deadlines"}
    return [name for name, query in checks.items() if empty(query)] + list(NOT_COLLECTED_YET)


def _consultancies(connection: sqlite3.Connection) -> list[dict[str, object]]:
    with_advice = connection.execute("SELECT COUNT(*) FROM case_timeline_case_summary WHERE economic_advisor_count > 0").fetchone()[0]
    timing = {r["economic_advisor"]: r for r in connection.execute(
        "SELECT economic_advisor, AVG(entry_days_after_opening) AS entry, AVG(days_present) AS permanence FROM v_dash_engagement_by_case GROUP BY economic_advisor")}
    return [{"name": r["economic_advisor"], "cases": r["cases"], "share": round(100.0 * r["cases"] / with_advice, 1) if with_advice else None, "docs": r["documents"],
             "meetings": r["meeting_documents"], "entry": _rounded(timing.get(r["economic_advisor"]), "entry"), "perm": _rounded(timing.get(r["economic_advisor"]), "permanence")}
            for r in connection.execute("SELECT * FROM v_dash_consultancy_activity ORDER BY cases DESC, economic_advisor")]


def _firms(connection: sqlite3.Connection) -> list[dict[str, object]]:
    values: dict[str, dict[str, int]] = {}
    for r in connection.execute("SELECT law_firm, economic_advisor, cases FROM v_dash_partnership"):
        values.setdefault(r["law_firm"], {})[r["economic_advisor"]] = r["cases"]
    return [{"firm": r["law_firm"], "portfolio": r["portfolio"], "withEcon": r["with_economic_advice"], "values": values.get(r["law_firm"], {})}
            for r in connection.execute("SELECT * FROM v_dash_firm_portfolio ORDER BY portfolio DESC, law_firm")]


def _requerentes(connection: sqlite3.Connection) -> list[dict[str, object]]:
    firms: dict[str, dict[str, int]] = {}
    for r in connection.execute("SELECT company_key, law_firm, cases FROM v_dash_requerentes_by_firm"):
        firms.setdefault(r["company_key"], {})[r["law_firm"]] = r["cases"]
    return [{"name": r["requerente"], "cnpjRaiz": r["cnpj_root"], "total": r["cases"], "sumario": r["summary_cases"] or 0, "ordinario": r["ordinary_cases"] or 0,
             "firms": firms.get(r["company_key"], {})}
            for r in connection.execute("SELECT * FROM v_dash_requerentes ORDER BY cases DESC, requerente")]


def _cases(connection: sqlite3.Connection) -> list[dict[str, object]]:
    firms = _names_by_case(connection, "representacao")
    advisors = _names_by_case(connection, "assessoria_economica")
    parties = {}
    for r in connection.execute("SELECT case_id, party_name FROM case_interested_parties ORDER BY case_id, position"):
        parties.setdefault(r["case_id"], []).append(r["party_name"])
    return [_case_row(r, parties.get(r["case_id"], []), firms.get(r["case_id"], []), advisors.get(r["case_id"], []))
            for r in connection.execute("SELECT * FROM v_dash_case_header ORDER BY opened_on DESC, case_number")]


def _case_row(r: sqlite3.Row, parties: list[str], firms: list[str], advisors: list[str]) -> dict[str, object]:
    year, month, day = (r["opened_on"] + "--").split("-")[:3]
    return {
        "processo": r["case_number"], "tipo": SEGMENT_LABEL.get(r["rite"], r["case_class"]), "autuacao": f"{day[:2]}/{month}/{year}", "year": int(year),
        "partes": " × ".join(parties), "escritorio": ", ".join(firms), "consultoria": ", ".join(advisors), "papel": None, "setor": r["sector_name"], "natureza": r["operation_nature"],
        "duracaoDias": r["days_to_closing"], "prazoLegal": r["legal_deadline_days"], "tempestividade": None, "status": STATUS_LABEL.get(r["phase"]),
        "complexo": True if r["complexo"] else None, "dee": bool(r["dee_involved"]), "hasMeeting": r["meeting_document_count"] > 0,
        "protocolosCount": r["protocol_count"], "andamentosCount": r["movement_count"], "processo_url": r["public_url"],
    }


def _names_by_case(connection: sqlite3.Connection, relation: str) -> dict[int, list[str]]:
    names: dict[int, list[str]] = {}
    for r in connection.execute("SELECT DISTINCT case_id, entity_name FROM case_timeline_participations WHERE relation = ? AND applies_to_case = 1"
                                " AND entity_name IS NOT NULL ORDER BY case_id, entity_name", (relation,)):
        names.setdefault(r["case_id"], []).append(r["entity_name"])
    return names


def _rounded(row: sqlite3.Row | None, key: str) -> int | None:
    return round(row[key]) if row is not None and row[key] is not None else None
