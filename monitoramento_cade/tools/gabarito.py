"""Gabarito humano: a planilha que uma pessoa preenche e a medida do sistema contra ela.

Usage:
  uv run python tools/gabarito.py modelo CONSOLIDADO.sqlite3 GABARITO.csv   # cria ou completa a planilha
  uv run python tools/gabarito.py avaliar CONSOLIDADO.sqlite3 GABARITO.csv  # acerto por campo

O sistema propõe; só a pessoa decide. Cada linha é um fato de um processo (classe, rito, desfecho, papel de uma parte,
quem representa quem) com o valor que o sistema dá hoje e o documento de onde ele vem. A pessoa abre o documento e
escreve em ``valor_correto`` o que o documento diz (``nao_se_aplica`` quando o fato não existe: "Fulano" não é parte),
e acrescenta linhas para o que o sistema não achou, com ``valor_do_sistema`` vazio. Nada preenchido por modelo ou pela
própria ferramenta conta como gabarito: medir o sistema contra ele mesmo não mede nada.

Refazer o ``modelo`` com a base nova mantém tudo o que a pessoa escreveu (a chave é processo, campo e item) e acrescenta
os fatos novos. O ``avaliar`` compara cada linha conferida com o valor que o sistema dá **agora**.
"""

import csv
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from pathlib import Path

COLUMNS = ("id_sei_process", "campo", "item", "valor_do_sistema", "documento", "valor_correto", "conferido_por", "observacao")
HUMAN_COLUMNS = ("valor_correto", "conferido_por", "observacao")
NOT_APPLICABLE = "nao_se_aplica"

# (campo, SQL that gives id_sei_process, item, valor_do_sistema, documento): one row per fact of each process.
_FACTS = (
    ("classe", "SELECT p.id_sei_process, '', COALESCE(c.case_class, ''), '' FROM processo p JOIN caso c ON c.id_case = p.id_case"),
    ("rito", "SELECT p.id_sei_process, '', COALESCE(c.rito, ''), '' FROM processo p JOIN caso c ON c.id_case = p.id_case"),
    ("encerrado_em", "SELECT p.id_sei_process, '', COALESCE(c.closed_on, ''), '' FROM processo p JOIN caso c ON c.id_case = p.id_case"),
    ("desfecho", "SELECT p.id_sei_process, '', COALESCE(r.resultado, ''), COALESCE(r.id_sei_document, '') FROM processo p"
                 " LEFT JOIN caso_resultado r ON r.id_sei_process = p.id_sei_process AND r.ordem_desc = 1"),
    ("papel_da_parte", "SELECT id_sei_process, party_name, role, '' FROM parte"),
    ("representacao", "SELECT p.id_sei_process, COALESCE(NULLIF(x.person_name, ''), x.entity_name) || ' -> ' || COALESCE(x.party_name, '?'), 'representa',"
                      " '' FROM caso_participacao x JOIN processo p ON p.id_case = x.id_case AND p.is_principal = 1 WHERE x.relation = 'representacao'"),
)


def system_facts(consolidated: Path) -> dict[tuple[str, str, str], dict[str, str]]:
    with closing(sqlite3.connect(f"file:{consolidated}?mode=ro", uri=True)) as connection:
        facts = {}
        for field, query in _FACTS:
            for process, item, value, document in connection.execute(query):
                facts[(process, field, item or "")] = {"valor_do_sistema": value or "", "documento": document or ""}
        return facts


def read_sheet(path: Path) -> dict[tuple[str, str, str], dict[str, str]]:
    if not path.is_file():
        return {}
    with path.open(encoding="utf-8", newline="") as handle:
        return {(row["id_sei_process"], row["campo"], row["item"]): row for row in csv.DictReader(handle)}


def write_template(consolidated: Path, sheet: Path) -> tuple[int, int]:
    """Writes the sheet: every current fact, keeping what a person wrote and the rows a person added."""
    existing, facts = read_sheet(sheet), system_facts(consolidated)
    rows = {}
    for key in sorted(set(existing) | set(facts)):
        row = dict(zip(COLUMNS, (*key, "", "", "", "", ""), strict=True))
        row.update({column: existing.get(key, {}).get(column, "") for column in HUMAN_COLUMNS})
        row.update(facts.get(key, {"valor_do_sistema": "", "documento": existing.get(key, {}).get("documento", "")}))
        rows[key] = row
    with sheet.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, COLUMNS)
        writer.writeheader()
        writer.writerows(rows.values())
    return len(rows), sum(1 for row in rows.values() if row["valor_correto"])


def evaluate(consolidated: Path, sheet: Path) -> dict[str, dict[str, int]]:
    """Per field: rows a person checked, how many the system gets right now, what it gives wrongly, and what it misses."""
    facts, report = system_facts(consolidated), {}
    for key, row in read_sheet(sheet).items():
        truth = row["valor_correto"].strip()
        if not truth:
            continue
        system = facts.get(key, {}).get("valor_do_sistema", "")
        counts = report.setdefault(key[1], Counter())
        counts["conferidas"] += 1
        if truth == NOT_APPLICABLE:
            counts["falso_positivo" if system else "certas"] += 1
        elif system == truth:
            counts["certas"] += 1
        elif not system:
            counts["nao_achadas"] += 1
        else:
            counts["erradas"] += 1
    return {field: dict(counts) for field, counts in sorted(report.items())}


def main(argv: list[str]) -> int:
    if len(argv) != 4 or argv[1] not in ("modelo", "avaliar"):
        print(__doc__, file=sys.stderr)
        return 2
    consolidated, sheet = Path(argv[2]), Path(argv[3])
    if argv[1] == "modelo":
        total, checked = write_template(consolidated, sheet)
        print(f"{sheet}: {total} linhas, {checked} conferidas por pessoa")
        return 0
    report = evaluate(consolidated, sheet)
    if not report:
        print("Nenhuma linha conferida: o gabarito ainda está vazio (valor_correto em branco).")
        return 1
    for field, counts in report.items():
        print(f"{field}: {counts}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
