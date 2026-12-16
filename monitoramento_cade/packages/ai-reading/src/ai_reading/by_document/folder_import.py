"""From the reading folders the runner wrote to the durable reading tables: every folder is checked (answer_check) and stored once.

Only the folders are read (``pacote.json`` carries the segments), so the tables can be rebuilt from them at any time. A reading already
imported is skipped by its id, unless it had no answer and its folder now has one (asked again): then the folder replaces it. A folder of a process that is not in the base is reported, never guessed.
"""

import json
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

from case_store.identifiers import normalize_process_number
from ai_reading.by_document.answer_check import check_reading, proof_holds
from ai_reading.storage.reading_tables import READING_TABLES
from run_toolkit.clock import utc_now_iso

_READING_COLUMNS = ("id_leitura", "case_id", "source_ref", "sei_document_id", "document_sha256", "text_extractor", "context_hash", "prompt_version",
                    "schema_version", "familia", "orgao", "nivel", "pedaco", "pedacos", "pack_id", "modelo_pedido", "modelo_usado", "esforco", "tokens_entrada",
                    "tokens_cache_criado_5m", "tokens_cache_criado_1h", "tokens_cache_lido", "tokens_saida", "tokens_raciocinio", "caracteres_texto_documento",
                    "custo_usd", "base_custo", "duracao_ms", "duracao_api_ms", "ttft_ms", "turnos", "stop_reason", "categoria", "categoria_trecho_id",
                    "categoria_prova", "categoria_prova_conferida", "descricao", "diligencia_json",
                    "motivo", "esquema_ok", "trechos_validos", "trechos_pedidos", "erros_conferencia", "git_commit", "code_modified", "executado_em", "importado_em",
                    "pasta")


@dataclass
class ImportSummary:
    imported: int = 0
    already_imported: int = 0
    without_answer: int = 0
    with_errors: int = 0
    unknown_process: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, object]:
        return {"importadas": self.imported, "ja_importadas": self.already_imported, "sem_resposta": self.without_answer, "com_erro_na_conferencia": self.with_errors,
                "processo_fora_da_base": sorted(set(self.unknown_process))}


def import_readings(connection: sqlite3.Connection, root: Path) -> ImportSummary:
    summary = ImportSummary()
    known = dict(connection.execute("SELECT id_leitura, categoria != '' FROM case_ai_readings"))  # id -> whether it has an answer
    imported_at = utc_now_iso()
    for meta_path in sorted(root.glob("*/*/meta.json")):
        folder = meta_path.parent
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        answered = not meta.get("sem_resposta", False)
        if meta["id_leitura"] in known and (known[meta["id_leitura"]] or not answered):
            summary.already_imported += 1
            continue
        case = connection.execute("SELECT case_id FROM cases WHERE normalized_number = ?", (normalize_process_number(meta["case_number"]),)).fetchone()
        if case is None:
            summary.unknown_process.append(meta["case_number"])
            continue
        pack = json.loads((folder / "pacote.json").read_text(encoding="utf-8"))
        answer = json.loads((folder / "resposta.json").read_text(encoding="utf-8"))
        if meta["id_leitura"] in known:  # the runner asked again after an answer out of shape: the new folder replaces the old reading
            for table in reversed(READING_TABLES):
                connection.execute(f"DELETE FROM {table} WHERE id_leitura = ?", (meta["id_leitura"],))
        _store(connection, case[0], folder, meta, pack, answer, imported_at, summary)
        known[meta["id_leitura"]] = answered
    connection.commit()
    return summary


def _store(connection: sqlite3.Connection, case_id: int, folder: Path, meta: dict, pack: dict, answer: object, imported_at: str, summary: ImportSummary) -> None:
    check = check_reading(pack, answer) if answer is not None else None
    summary.imported += 1
    summary.without_answer += answer is None
    summary.with_errors += bool(check and check.errors)
    tokens = meta.get("tokens", {})
    answer = answer if isinstance(answer, dict) else {}
    segments = {int(s["id"]): s for s in pack["trechos"]}
    category_proof = answer.get("categoria_prova") if isinstance(answer.get("categoria_prova"), dict) else {}
    category_segment, category_words = _proof_of(category_proof, segments)
    values = (meta["id_leitura"], case_id, meta["source_ref"], meta["sei"], meta["sha256"], meta["extrator"], meta["contexto"], meta["prompt_version"],
              meta["schema_version"], meta["familia"], meta["orgao"], meta["nivel"], meta["pedaco"], meta["pedacos"], meta["pack_id"], meta["modelo_pedido"],
              meta.get("modelo_usado") or meta["modelo_pedido"], meta["esforco"], tokens.get("entrada", 0), tokens.get("cache_criado_5m", 0),
              tokens.get("cache_criado_1h", 0), tokens.get("cache_lido", 0), tokens.get("saida", 0), tokens.get("raciocinio", 0),
              meta.get("caracteres_texto_documento", 0), float(meta.get("custo_usd", 0.0)), meta.get("base_custo", ""), meta.get("duracao_ms", 0),
              meta.get("duracao_api_ms", 0), meta.get("ttft_ms", 0), meta.get("turnos", 0), meta.get("stop_reason", ""), str(answer.get("categoria", "")),
              category_segment, category_words, int(_proof_found(category_words, segments.get(category_segment))), str(answer.get("descricao", "")), json.dumps(answer["diligencia"], ensure_ascii=False) if "diligencia" in answer else "", str(answer.get("motivo", "")),
              int(check.schema_ok) if check else 0, check.segments_valid if check else 0, check.segments_asked if check else 0,
              "; ".join(check.errors) if check else str(meta.get("motivo_sem_resposta", "sem resposta")), meta.get("git_commit", ""), int(bool(meta.get("code_modified"))),
              meta.get("executado_em", ""), imported_at, str(folder))
    connection.execute(f"INSERT INTO case_ai_readings ({', '.join(_READING_COLUMNS)}) VALUES ({', '.join('?' * len(_READING_COLUMNS))})", values)
    _store_list(connection, meta["id_leitura"], segments, answer.get("afirmacoes"), "case_ai_reading_assertions",
                lambda item, page, text: (item.get("campo", ""), str(item.get("valor", "")), page, text))
    _store_list(connection, meta["id_leitura"], segments, answer.get("atos"), "case_ai_reading_acts",
                lambda item, page, text: (item.get("ato", ""), item.get("data", ""), item.get("orgao", ""), page, text))
    _store_list(connection, meta["id_leitura"], segments, answer.get("partes"), "case_ai_reading_parties",
                lambda item, page, text: (item.get("nome", ""), item.get("papel", ""), item.get("cnpj", ""), item.get("habilitacao", "nao_informada"), page, text))
    _store_list(connection, meta["id_leitura"], segments, answer.get("representacao"), "case_ai_reading_representation",
                lambda item, page, text: (*(item.get(k, "") for k in ("parte", "escritorio", "advogado", "oab", "consultoria", "consultor")), page, text))
    _store_list(connection, meta["id_leitura"], segments, answer.get("processos_citados"), "case_ai_reading_citations",
                lambda item, page, text: (item.get("numero", ""), item.get("relacao", ""), page, text))


_COLUMNS = {"case_ai_reading_assertions": "campo, valor, trecho_id, pagina, trecho", "case_ai_reading_acts": "ato, data, orgao, trecho_id, pagina, trecho",
            "case_ai_reading_parties": "nome, papel, cnpj, habilitacao, trecho_id, pagina, trecho",
            "case_ai_reading_representation": "parte, escritorio, advogado, oab, consultoria, consultor, trecho_id, pagina, trecho",
            "case_ai_reading_citations": "numero, relacao, trecho_id, pagina, trecho"}


def _store_list(connection: sqlite3.Connection, reading_id: str, segments: dict, items: object, table: str, row_of) -> None:
    """Each item with the page and the text of the segment it points at, and its proof: ``verificado`` says whether that segment exists in the
    pack, ``prova_conferida`` whether the words given as proof are in it (answer_check.proof_holds)."""
    rows = []
    for order, item in enumerate(items if isinstance(items, list) else [], start=1):
        if not isinstance(item, dict):
            continue
        segment_id, words = _proof_of(item, segments)
        segment = segments.get(segment_id)
        values = list(row_of(item, segment["pagina"] if segment else 0, segment["texto"] if segment else ""))
        values.insert(_COLUMNS[table].split(", ").index("trecho_id"), segment_id)
        rows.append((reading_id, order, *values, int(segment is not None), words, str(item.get("contexto", "")), int(_proof_found(words, segment))))
    if rows:
        connection.executemany(f"INSERT INTO {table} (id_leitura, ordem, {_COLUMNS[table]}, verificado, prova, contexto, prova_conferida)"
                               f" VALUES ({', '.join('?' * len(rows[0]))})", rows)


def _proof_of(item: dict, segments: dict) -> tuple[int, str]:
    segment = item.get("trecho_id") if isinstance(item.get("trecho_id"), int) else 0
    return segment, str(item.get("prova", ""))


def _proof_found(words: str, segment: dict | None) -> bool:
    return segment is not None and proof_holds(words, str(segment["texto"]))
