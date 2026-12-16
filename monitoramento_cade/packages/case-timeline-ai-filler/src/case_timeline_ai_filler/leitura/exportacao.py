"""From the documents of the processing base to reading packs: triage by kind first (no call for metadata), then one pack per piece.

Reads the database and the text store; sends nothing anywhere. A document already read under the same key is still exported: the runner
skips it when its folder already holds the answer, so the pack file always says what the whole reading would be.
"""

import sqlite3
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from case_timeline_ai_filler.leitura.escopo import ALL, case_scope, in_stage
from case_timeline_ai_filler.leitura.esquema import METADATA, level_of
from case_timeline_ai_filler.leitura.pacote import ReadingDocument, ReadingScope, build_reading_packs
from case_timeline_ai_filler.leitura.vocabulario import family_of
from case_timeline_builder.extraction.document_text import OK, DocumentText

TextOf = Callable[[Path, str, str], DocumentText]  # (file path, format, sha256) -> text, from the store when already read

_DOCUMENTS_SQL = """
SELECT c.case_id, c.formatted_number, c.normalized_number, COALESCE(s.case_class, '') AS case_class, d.source_ref, d.sei_document_id, d.title, d.document_kind,
       d.document_date, d.author_role, p.unit, p.current_file_path, p.current_file_format, p.current_file_sha256, p.is_cancelled
FROM case_timeline_documents d
JOIN cases c ON c.case_id = d.case_id
LEFT JOIN case_timeline_case_summary s ON s.case_id = d.case_id
JOIN case_protocols p ON p.case_id = d.case_id AND d.source_ref = 'protocol:' || p.protocol_number
WHERE (? = '' OR c.normalized_number = ?)
ORDER BY c.formatted_number, d.document_date, d.sei_document_id
"""


@dataclass
class ReadingBatch:
    packs: list[dict[str, object]] = field(default_factory=list)
    skipped: Counter = field(default_factory=Counter)  # reason -> documents
    by_level: Counter = field(default_factory=Counter)  # level -> documents sent
    by_family: Counter = field(default_factory=Counter)
    characters: int = 0

    def summary(self) -> dict[str, object]:
        documents = len({(p["case_number"], p["source_ref"]) for p in self.packs})
        return {"documentos_a_ler": documents, "pacotes": len(self.packs), "caracteres_de_texto": self.characters,
                "tokens_de_texto_estimados": self.characters // 4, "por_nivel": dict(self.by_level), "por_familia": dict(self.by_family),
                "fora_da_leitura": dict(self.skipped)}


def build_reading_batch(connection: sqlite3.Connection, text_of: TextOf, files_root: Path, *, normalized_number: str = "", stage: str = ALL,
                        justification: str = "motivo", piece_chars: int = 24_000) -> ReadingBatch:
    batch = ReadingBatch()
    parties = _interested_parties(connection)
    scopes: dict[int, tuple[bool, bool]] = {}
    cursor = connection.cursor()
    cursor.row_factory = sqlite3.Row
    for row in cursor.execute(_DOCUMENTS_SQL, (normalized_number, normalized_number)).fetchall():
        family, level = family_of(row["case_class"]), level_of(row["document_kind"])
        reason = _reason_to_skip(row, level) or ("" if in_stage(stage, family, row["document_kind"]) else f"fora_da_etapa:{stage}")
        if reason:
            batch.skipped[reason] += 1
            continue
        text = text_of(files_root / row["current_file_path"], row["current_file_format"], row["current_file_sha256"])
        if text.status != OK:
            batch.skipped[f"texto_nao_lido:{text.status}"] += 1
            continue
        if row["case_id"] not in scopes:
            scopes[row["case_id"]] = case_scope(connection, row["case_id"], family) if stage != "ancoras" else (False, False)
        without_tribunal, without_preparatory = scopes[row["case_id"]]
        document = ReadingDocument(row["formatted_number"], row["case_class"], parties.get(row["case_id"], ()), row["source_ref"], row["sei_document_id"],
                                   row["title"], row["document_kind"], row["document_date"], row["unit"], row["author_role"], row["current_file_sha256"],
                                   text.extractor, text.pages)
        packs = build_reading_packs(document, ReadingScope(level, justification, piece_chars, without_tribunal, without_preparatory))
        if not packs:
            batch.skipped["texto_vazio_depois_da_limpeza"] += 1
            continue
        batch.packs.extend(packs)
        batch.by_level[level] += 1
        batch.by_family[family] += 1
        batch.characters += sum(int(p["leitura"]["caracteres_texto"]) for p in packs)  # type: ignore[index]
    return batch


def _reason_to_skip(row: sqlite3.Row, level: str) -> str:
    if level == METADATA:
        return "metadados"  # category and description come from the kind and the title (5.1)
    if row["is_cancelled"]:
        return "cancelado"
    if not row["current_file_sha256"] or not row["current_file_path"]:
        return "sem_arquivo_baixado"
    return ""


def _interested_parties(connection: sqlite3.Connection) -> dict[int, tuple[str, ...]]:
    by_case: dict[int, list[str]] = {}
    for case_id, name in connection.execute("SELECT case_id, party_name FROM case_interested_parties ORDER BY case_id, position"):
        by_case.setdefault(case_id, []).append(name)
    return {case_id: tuple(names) for case_id, names in by_case.items()}
