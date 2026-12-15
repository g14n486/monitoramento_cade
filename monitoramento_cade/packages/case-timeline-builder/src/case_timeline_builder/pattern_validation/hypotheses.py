"""The hypotheses, each a measure split by development and test. Thresholds are constants: changing one is a visible commit.

H1 running lines exist in long documents; H1b they name the organization that wrote the document; H2 a mention without a
proven owner becomes one row per candidate party; H4 in a party's petition the OAB numbers sit in the signature block.
H3 (who owns each row of a table) failed on test in its border form; its revised form comes with phase 5, on the positions of phase 1.
"""

import re
import sqlite3
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from text_tools.text_matching import normalize_for_matching
from case_timeline_builder.extraction.running_lines import MIN_PAGES, line_key, running_lines
from case_timeline_builder.pattern_validation.corpus import CorpusDocument
from case_timeline_builder.pattern_validation.split import SPLITS, CaseSplit


@dataclass(frozen=True, slots=True)
class Hypothesis:
    hypothesis_id: str
    statement: str


HYPOTHESES = (
    Hypothesis("H1", "Em documento com >= 4 páginas, uma linha entre as 3 primeiras ou 3 últimas da página, repetida em >= 60% das páginas "
                     "(dígitos ignorados), é cabeçalho ou rodapé; as menções nela são um único fato do documento."),
    Hypothesis("H1b", "O timbrado (linha corrente que não é carimbo do SEI nem número de página) nomeia a organização autora."),
    Hypothesis("H2", "Uma menção sem dono provado vira uma linha por parte candidata (linhas >= 2x as ocorrências distintas)."),
    Hypothesis("H4", "Em petições, as inscrições OAB ficam nas 2 últimas páginas (bloco de assinatura): > 50% delas."),
)

_STAMP = re.compile(r"sei|assinad|autenticidade|vers[aã]o (?:p[uú]blica|de acesso)|confidencial|restrit", re.IGNORECASE)
_PAGE_NUMBER = re.compile(r"[#\s/\-–ºpágina.of]+", re.IGNORECASE)  # only digits, separators and the word "página"
_OAB = re.compile(r"\bOAB\s*/?\s*[A-Z]{2}\b|\bOAB\b[^\n]{0,15}\d{3}", re.IGNORECASE)
SIGNATURE_PAGES = 2
MIN_PAGES_FOR_SIGNATURE = 3
LETTERHEADS_LISTED = 15


def kind_of_running_line(key: str) -> str:
    if _STAMP.search(key):
        return "carimbo_sei"
    return "numero_de_pagina" if _PAGE_NUMBER.fullmatch(key) else "outro"


def _by_split(make: type = dict) -> dict:
    return {split: make() for split in SPLITS}


def running_line_coverage(documents: Iterable[CorpusDocument]) -> dict[str, dict[str, object]]:
    """H1: long documents, how many have a running line, and of what kind."""
    result = {split: {"documentos_longos": 0, "com_linha_corrente": 0, "tipos": Counter()} for split in SPLITS}
    for document in documents:
        if len(document.pages) < MIN_PAGES:
            continue
        lines = running_lines(document.pages)
        counts = result[document.split]
        counts["documentos_longos"] += 1
        counts["com_linha_corrente"] += bool(lines)
        counts["tipos"].update(kind_of_running_line(key) for key in lines)
    return {split: {**counts, "tipos": dict(counts["tipos"])} for split, counts in result.items()}


def _terms_pattern(terms: Sequence[str]) -> re.Pattern[str] | None:
    normalized = sorted({normalize_for_matching(t) for t in terms if len(normalize_for_matching(t)) >= 3}, key=len, reverse=True)
    return re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, normalized)) + r")(?!\w)") if normalized else None


def dictionary_terms_in_running_lines(documents: Iterable[CorpusDocument], terms: Sequence[str]) -> dict[str, dict[str, int]]:
    """H1: of the occurrences of dictionary terms in long documents, how many sit on a running line."""
    result = {split: {"ocorrencias": 0, "em_linha_corrente": 0} for split in SPLITS}
    pattern = _terms_pattern(terms)
    for document in documents:
        if pattern is None or len(document.pages) < MIN_PAGES:
            continue
        running = running_lines(document.pages)
        for page in document.pages:
            for line in page.splitlines():
                hits = len(pattern.findall(normalize_for_matching(line)))
                result[document.split]["ocorrencias"] += hits
                result[document.split]["em_linha_corrente"] += hits if hits and line_key(line) in running else 0
    return result


def letterheads(documents: Iterable[CorpusDocument], terms: Sequence[str]) -> dict[str, list[dict[str, object]]]:
    """H1b: the running lines that are neither stamps nor page numbers, most frequent first, and whether the dictionary knows them."""
    pattern = _terms_pattern(terms)
    counts = _by_split(Counter)
    for document in documents:
        counts[document.split].update(key for key in running_lines(document.pages) if kind_of_running_line(key) == "outro")
    return {split: [{"linha": key, "documentos": n, "no_dicionario": bool(pattern and pattern.search(normalize_for_matching(key)))}
                    for key, n in found.most_common(LETTERHEADS_LISTED)] for split, found in counts.items()}


def signature_zone(documents: Iterable[CorpusDocument], kinds: Sequence[str]) -> dict[str, dict[str, object]]:
    """H4: share of the OAB numbers of these kinds of document found on their last pages, next to the share of pages those are."""
    tallies = {split: {"documentos": 0, "oab": 0, "no_fim": 0, "fracao_de_paginas": 0.0} for split in SPLITS}
    for document in documents:
        pages = len(document.pages)
        if document.kind not in kinds or pages < MIN_PAGES_FOR_SIGNATURE:
            continue
        tally = tallies[document.split]
        tally["documentos"] += 1
        tally["fracao_de_paginas"] += SIGNATURE_PAGES / pages
        for index, page in enumerate(document.pages):
            found = len(_OAB.findall(page))
            tally["oab"] += found
            tally["no_fim"] += found if index >= pages - SIGNATURE_PAGES else 0
    return {split: {"documentos": t["documentos"], "oab": t["oab"],
                    "nas_2_ultimas_paginas": round(t["no_fim"] / t["oab"], 2) if t["oab"] else None,
                    "essas_paginas_sao_do_documento": round(t["fracao_de_paginas"] / t["documentos"], 2) if t["documentos"] else None}
            for split, t in tallies.items()}


def mention_multiplication(connection: sqlite3.Connection, split: CaseSplit) -> dict[str, dict[str, int]]:
    """H2: mention rows against distinct occurrences (case, entity, document, page, term) and distinct relations (case, entity)."""
    rows, occurrences, relations = Counter(), _by_split(set), _by_split(set)
    for case_number, entity, document_ref, page, term in connection.execute(
            "SELECT c.formatted_number, p.entity_name, p.document_ref, p.page, p.matched_text FROM case_timeline_participations p"
            " JOIN cases c USING (case_id) WHERE p.relation = 'mencao'"):
        which = split.of(case_number)
        rows[which] += 1
        occurrences[which].add((case_number, entity, document_ref, page, term))
        relations[which].add((case_number, entity))
    return {which: {"linhas": rows[which], "ocorrencias_distintas": len(occurrences[which]), "relacoes": len(relations[which])} for which in SPLITS}

