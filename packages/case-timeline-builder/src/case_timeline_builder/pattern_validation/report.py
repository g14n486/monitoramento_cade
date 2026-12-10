"""One report of every hypothesis, with the split and the code it was measured with, so a number can be traced back."""

import sqlite3
from pathlib import Path

from run_toolkit.code_version import current_code_version
from case_timeline_builder.domain.dictionaries import Dictionaries
from case_timeline_builder.pattern_validation.corpus import corpus
from case_timeline_builder.pattern_validation.hypotheses import (HYPOTHESES, dictionary_terms_in_running_lines, letterheads, mention_multiplication,
                                                                 running_line_coverage, signature_zone)
from case_timeline_builder.extraction.text_store import TextStore
from case_timeline_builder.pattern_validation.split import SPLITS, CaseSplit

SIGNATURE_KINDS = {"peticao": ("peticao",), "procuracao_e_substabelecimento": ("procuracao", "substabelecimento"),
                   "formulario_de_notificacao": ("formulario_notificacao", "notificacao")}
WAITING = {"H3": "dono de cada linha de tabela: refutada no teste na forma por bordas; a forma revista (etiqueta estrutural mais próxima, "
                  "sobre as posições da fase 1) entra com a fase 5 do plano"}


def dictionary_terms(dictionaries: Dictionaries) -> tuple[str, ...]:
    return tuple(term for entity in dictionaries.entities for term in (entity.name, *entity.aliases, *entity.people))


def validation_report(connection: sqlite3.Connection, split: CaseSplit, split_file: Path, dictionaries: Dictionaries, files_root: Path,
                      text_store: TextStore) -> dict[str, object]:
    documents = list(corpus(connection, split, files_root, text_store))
    terms = dictionary_terms(dictionaries)
    cases = [row[0] for row in connection.execute("SELECT formatted_number FROM cases ORDER BY formatted_number")]
    code = current_code_version()
    return {
        "divisao": {"arquivo": str(split_file), "sha256": split.sha256, **{which: [c for c in cases if split.of(c) == which] for which in SPLITS}},
        "codigo": {"commit": code.git_commit, "modificado": code.modified},
        "documentos": {which: sum(d.split == which for d in documents) for which in SPLITS},
        "hipoteses": {h.hypothesis_id: h.statement for h in HYPOTHESES},
        "resultados": {
            "H1": {"cobertura": running_line_coverage(documents), "termos_do_dicionario": dictionary_terms_in_running_lines(documents, terms)},
            "H1b": letterheads(documents, terms),
            "H2": mention_multiplication(connection, split),
            "H4": {name: signature_zone(documents, kinds) for name, kinds in SIGNATURE_KINDS.items()},
        },
        "aguardando": WAITING,
    }
