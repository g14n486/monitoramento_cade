"""Citation dossiers: everything a rule knows about one process cited by one case, packed so that a model only has to read and classify.

The heavy lifting is done here, not by the model: how many times and where the process is cited, whether in a
footnote of a technical note, whether the portal lists it as related, the class of both processes, and how many
cases of the base cite it. Those facts travel in ``citation.signals`` and are never quotable. The ``pages`` hold
only literal excerpts (the sentence around each mention, the text of the note and the sentence that calls it), so
the answer's quote can be checked word for word, as for any other pack.
"""

import hashlib
import sqlite3

from ai_reading.answers.schemas import CITATION_SCHEMA, CITATION_VARIABLE

CITATION_PROMPT_VERSION = "c2"  # c2: contexto beside the quote
CITATION_SOURCE_PREFIX = "citation:"
MAX_EXCERPTS = 8
MAX_EXCERPT_CHARS = 5000
CITATION_INSTRUCTIONS = (
    "Você recebe um dossiê sobre um processo citado por outro processo do CADE. O bloco 'citacao.sinais' traz fatos já contados pelo "
    "programa (quantas vezes, em que documentos, se em nota de rodapé, a classe de cada processo, se o portal os lista como relacionados); "
    "use-os como contexto, mas responda pelo que os trechos dizem. Trechos de 'pages' são literais. "
    "Devolva um JSON {\"answer\": {\"funcao\": ..., \"materia\": ..., \"uso\": ...}, \"quote\": \"trecho literal\", \"page\": N, "
    "\"contexto\": \"o que o trecho mostra\"}: cada valor tem de ser um dos permitidos em answer_schema; o trecho é a prova, copiado sem alteração "
    "da página N, e mostra o uso da citação; o contexto diz numa frase curta para que o documento cita o processo (\"segue o precedente sobre "
    "mercado relevante\"). "
    "Precedente é uma decisão anterior usada como fundamento ou parâmetro; um processo das mesmas partes, um apartado ou o próprio caso em "
    "outra fase é processo_conexo; um número citado só para situar um fato é referencia_factual. Se os trechos não permitem dizer, devolva "
    "{\"answer\": null, \"reason\": \"motivo curto\"}."
)

_SIGNALS_SQL = """
SELECT s.*, c.case_id FROM v_case_timeline_precedent_signals s JOIN cases c ON c.formatted_number = s.case_number
WHERE (? = '' OR c.normalized_number = ?) ORDER BY s.case_number, s.cited_process
"""
_MENTIONS_SQL = """
SELECT m.page, m.in_footnote, m.footnote_number, m.cited_class, m.class_basis, m.excerpt, m.marker_excerpt, d.sei_document_id, d.title,
       d.document_kind, d.document_date, d.author_role, COALESCE(p.current_file_sha256, '') AS sha256
FROM case_timeline_citation_mentions m
JOIN case_timeline_documents d ON d.case_id = m.case_id AND d.source_ref = m.document_ref
LEFT JOIN case_protocols p ON p.case_id = m.case_id AND m.document_ref = 'protocol:' || p.protocol_number
WHERE m.case_id = ? AND m.cited_process = ?
ORDER BY m.in_footnote DESC, d.document_kind IN ('nota_tecnica', 'voto', 'parecer', 'despacho_decisorio') DESC, d.document_date, m.position
"""
_SIGNAL_KEYS = ("citing_class", "cited_class", "cited_class_basis", "same_class", "related", "cited_case_in_base", "mentions", "footnote_mentions",
                "documents", "mentions_in_decision_documents", "footnote_mentions_in_technical_notes", "document_kinds", "first_cited_on", "cases_citing")


def build_citation_packs(connection: sqlite3.Connection, *, normalized_number: str = "", logic_hash: str = "") -> tuple[dict[str, object], ...]:
    packs = []
    for signal in connection.execute(_SIGNALS_SQL, (normalized_number, normalized_number)).fetchall():
        mentions = connection.execute(_MENTIONS_SQL, (signal["case_id"], signal["cited_process"])).fetchall()
        packs.append(citation_pack(dict(signal), [dict(m) for m in mentions], logic_hash))
    return tuple(packs)


def citation_pack(signal: dict[str, object], mentions: list[dict[str, object]], logic_hash: str) -> dict[str, object]:
    pages, sources, truncated = _excerpts(mentions)
    digest = hashlib.sha256("|".join(sorted({str(m["sha256"]) for m in mentions})).encode("utf-8")).hexdigest()
    source_ref = CITATION_SOURCE_PREFIX + str(signal["cited_process"])
    key = "|".join((str(signal["case_number"]), CITATION_VARIABLE, source_ref, digest, CITATION_PROMPT_VERSION, logic_hash))
    return {
        "pack_id": hashlib.sha256(key.encode("utf-8")).hexdigest()[:16],
        "prompt_version": CITATION_PROMPT_VERSION,
        "instructions": CITATION_INSTRUCTIONS,
        "variable": CITATION_VARIABLE,
        "question": CITATION_SCHEMA.question,
        "answer_schema": CITATION_SCHEMA.describe(),
        "case": {"number": signal["case_number"], "class": signal["citing_class"]},
        "citacao": {"processo_citado": signal["cited_process"], "sinais": {key: signal[key] for key in _SIGNAL_KEYS}, "trechos": sources},
        "document": {"sei_document_id": "", "title": f"Citações de {signal['cited_process']}", "kind": "dossie_citacao", "date": signal["first_cited_on"] or "",
                     "source_ref": source_ref, "sha256": digest, "pages_total": len(pages)},
        "builder_logic_hash": logic_hash,
        "pages": pages,
        "truncated": truncated,
    }


def _excerpts(mentions: list[dict[str, object]]) -> tuple[list[dict[str, object]], list[dict[str, object]], bool]:
    """Footnotes and decision documents first; each distinct literal excerpt once; capped in number and size."""
    pages: list[dict[str, object]] = []
    sources: list[dict[str, object]] = []
    seen: set[str] = set()
    size = 0
    candidates = [(m, str(m["excerpt"]), "nota_de_rodape" if m["in_footnote"] else "corpo") for m in mentions]
    candidates += [(m, str(m["marker_excerpt"]), "chamada_da_nota") for m in mentions if m["marker_excerpt"]]
    candidates.sort(key=lambda c: c[2] == "chamada_da_nota")  # stable: a note's call comes after the excerpts themselves
    for mention, text, where in candidates:
        if not text or text in seen:
            continue
        if len(pages) >= MAX_EXCERPTS or size + len(text) > MAX_EXCERPT_CHARS:
            return pages, sources, True
        seen.add(text)
        size += len(text)
        pages.append({"page": len(pages) + 1, "text": text})
        sources.append({"page": len(pages), "onde": where, "nota": mention["footnote_number"], "documento": mention["title"],
                        "sei": mention["sei_document_id"], "tipo": mention["document_kind"], "data": mention["document_date"],
                        "autor": mention["author_role"], "classe_no_texto": mention["cited_class"], "rotulo": mention["class_basis"]})
    return pages, sources, False
