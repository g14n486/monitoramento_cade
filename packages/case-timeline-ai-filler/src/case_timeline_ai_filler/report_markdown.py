"""A report as text a person reads: the notice first, then totals, tables and the bottlenecks."""


def render_markdown(report: dict[str, object]) -> str:
    lines = ["# Relatório de execução", "", f"> {report['aviso']}", ""]
    for key, value in report.items():
        if key == "aviso":
            continue
        lines += [f"## {_title(key)}", ""] + _body(value) + [""]
    return "\n".join(lines)


def _title(key: str) -> str:
    return key.replace("_", " ").capitalize()


def _body(value: object) -> list[str]:
    if isinstance(value, list) and value and all(isinstance(row, dict) for row in value):
        return _table(value)
    if isinstance(value, dict):
        return [f"- {_title(str(k))}: {_scalar(v)}" for k, v in value.items()] or ["- (nenhum)"]
    if isinstance(value, list):
        return [f"- {_scalar(item)}" for item in value] or ["- (nenhum)"]
    return [_scalar(value)]


def _table(rows: list[dict[str, object]]) -> list[str]:
    columns = list(rows[0])
    return ["| " + " | ".join(_title(c) for c in columns) + " |", "|" + "---|" * len(columns)] + \
           ["| " + " | ".join(_scalar(row.get(c)) for c in columns) + " |" for row in rows]


def _scalar(value: object) -> str:
    return "desconhecido" if value is None else str(value)
