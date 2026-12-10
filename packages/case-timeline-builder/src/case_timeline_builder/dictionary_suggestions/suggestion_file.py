"""``dict/sugestoes.csv``: where suggestions wait for a person's decision, opened in a spreadsheet like the other dictionaries.

The file is written by the commands (new suggestions appended, decisions recorded) and edited by a person only in the
``decisao`` and ``motivo`` columns. It lives with the dictionary, so every version and every git commit keeps the
decisions too: a rejected suggestion is remembered even if the database is lost.
"""

import csv
import io
from collections.abc import Iterable
from pathlib import Path

from run_toolkit.atomic_files import write_file_atomically
from case_timeline_builder.dictionary_suggestions.suggestion import DECISIONS, FIELDS, Suggestion
from case_timeline_builder.domain.dictionaries import KIND_BY_FILE
from case_timeline_builder.domain.editable_tables import read_rows, require

SUGGESTIONS_FILE = "sugestoes.csv"
COLUMNS = ("id", "entidade", "tipo_entidade", "campo", "valor", "processo", "documento", "pagina", "trecho", "impacto_participacoes", "impacto_processos",
           "exemplos", "origem", "decisao", "motivo")


def read_suggestions(dict_dir: Path) -> list[Suggestion]:
    path = dict_dir / SUGGESTIONS_FILE
    suggestions = []
    for line, row in read_rows(path, COLUMNS):
        require(row["campo"] in FIELDS, path, line, f"campo '{row['campo']}' não é um de {', '.join(FIELDS)}")
        require(row["tipo_entidade"] in KIND_BY_FILE.values(), path, line, f"tipo_entidade '{row['tipo_entidade']}' desconhecido")
        require(row["decisao"].strip().lower() in DECISIONS, path, line,
                f"decisao '{row['decisao']}': escreva aceitar ou rejeitar (ou deixe vazia para decidir depois)")
        suggestions.append(Suggestion(row["entidade"], row["tipo_entidade"], row["campo"], row["valor"], row["processo"], row["documento"],
                                      int(row["pagina"] or 0), row["trecho"], row["origem"], int(row["impacto_participacoes"] or 0),
                                      int(row["impacto_processos"] or 0), row["exemplos"], row["decisao"].strip().lower(), row["motivo"]))
    return suggestions


def append_suggestions(dict_dir: Path, suggestions: Iterable[Suggestion]) -> int:
    existing = read_suggestions(dict_dir)
    added = list(suggestions)
    write_suggestions(dict_dir, [*existing, *added])
    return len(added)


def write_suggestions(dict_dir: Path, suggestions: list[Suggestion]) -> None:
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\n")
    writer.writerow(COLUMNS)
    for s in suggestions:
        writer.writerow((s.suggestion_id, s.entity, s.entity_kind, s.field, s.value, s.case_number, s.document, s.page, s.excerpt,
                         s.impact_participations, s.impact_cases, s.examples, s.origin, s.decision, s.reason))
    write_file_atomically(dict_dir / SUGGESTIONS_FILE, buffer.getvalue().encode("utf-8"))
