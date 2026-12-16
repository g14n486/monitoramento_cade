"""The readings by document, from ai-reading' durable tables to the consolidated base, by SQL plus the name keys in Python.

Every reading is copied (comparing two models is a join); ``vigente`` marks, for each document and piece, the latest reading of the method
``[leitura]`` chooses (empty selectors: the latest of any). A person's correction (``dict/correcoes.csv``) becomes an assertion of
``metodo = 'humano'``, which wins over any reading and survives any reread. Without ai-reading' tables nothing is loaded.
"""

import csv
import hashlib
import sqlite3
from pathlib import Path

from run_toolkit.reading_settings import DEFAULT_READING_SETTINGS, ReadingSettings

from consolidation.name_keys import cnpj_root, name_key
from consolidation.sources import table_exists

RULES_CSV = Path(__file__).with_name("regra_agregacao.csv")
INVARIANTS_CSV = Path(__file__).with_name("invariantes.csv")
CORRECTIONS_COLUMNS = ("processo", "campo", "valor", "autor", "data", "motivo")

_READINGS_SQL = """
INSERT INTO consolidado.leitura
SELECT r.id_leitura, pr.id_case, c.formatted_number, r.sei_document_id, COALESCE(d.document_date, ''), COALESCE(d.document_kind, ''), r.familia, r.orgao, r.nivel,
       r.pedaco, r.pedacos, r.prompt_version, r.schema_version, r.modelo_pedido, r.modelo_usado, r.esforco, '', r.tokens_entrada, r.tokens_cache_criado_5m,
       r.tokens_cache_criado_1h, r.tokens_cache_lido, r.tokens_saida, r.tokens_raciocinio, r.caracteres_texto_documento, r.custo_usd, r.base_custo, r.duracao_ms,
       r.duracao_api_ms, r.ttft_ms, r.turnos, r.stop_reason, r.categoria, r.descricao, r.motivo, r.esquema_ok, r.trechos_validos, r.trechos_pedidos,
       r.erros_conferencia, r.executado_em, r.pasta, 0, {category_proof},
       CASE WHEN r.schema_version LIKE '%/1.%' THEN 0 ELSE 1 END  -- revision 1 of the schema asked no proof (schema.py, SCHEMA_REVISION)
FROM case_ai_readings r
JOIN cases c ON c.case_id = r.case_id
JOIN consolidado.processo pr ON pr.id_sei_process = c.formatted_number
LEFT JOIN case_timeline_documents d ON d.case_id = r.case_id AND d.source_ref = r.source_ref
"""
# The current reading of a document is a whole set of pieces: the latest reading chooses the way (prompt, model, effort, number of pieces),
# and each piece of that way is its latest reading. Old pieces of another cut (a different pedaco_caracteres) never mix in.
_CURRENT_SQL = """
WITH eligible AS (SELECT * FROM consolidado.leitura
                  WHERE (? = '' OR prompt_version = ?) AND (? = '' OR modelo_usado = ? OR modelo_pedido = ?) AND (? = '' OR esforco = ?)),
     chosen AS (SELECT * FROM (SELECT e.*, ROW_NUMBER() OVER (PARTITION BY id_sei_process, id_sei_document ORDER BY executado_em DESC, id_leitura) AS n
                               FROM eligible e) AS ranked WHERE n = 1),
     pieces AS (SELECT e.id_leitura, ROW_NUMBER() OVER (PARTITION BY e.id_sei_process, e.id_sei_document, e.pedaco ORDER BY e.executado_em DESC, e.id_leitura) AS m
                FROM eligible e JOIN chosen c ON c.id_sei_process = e.id_sei_process AND c.id_sei_document = e.id_sei_document
                 AND c.prompt_version = e.prompt_version AND c.modelo_usado = e.modelo_usado AND c.esforco = e.esforco AND c.pedacos = e.pedacos)
UPDATE consolidado.leitura SET vigente = 1 WHERE id_leitura IN (SELECT id_leitura FROM pieces WHERE m = 1)
"""
_LISTS = {
    "afirmacao": ("SELECT l.id_case, l.id_sei_process, l.id_sei_document, l.document_date, l.familia, l.orgao, s.campo, s.valor, s.pagina, s.trecho, s.verificado,"
                  " 'llm', l.id_leitura, {proof} FROM case_ai_reading_assertions s JOIN consolidado.leitura l ON l.id_leitura = s.id_leitura"),
    "ato": ("SELECT l.id_case, l.id_sei_process, l.id_sei_document, s.data, s.ato, s.orgao, l.orgao, s.pagina, s.trecho, s.verificado, l.id_leitura, {proof}"
            " FROM case_ai_reading_acts s JOIN consolidado.leitura l ON l.id_leitura = s.id_leitura"),
    "leitura_processo_citado": ("SELECT l.id_sei_process, l.id_sei_document, s.numero, s.relacao, s.verificado, l.id_leitura, {page_and_segment}, {proof}"
                                " FROM case_ai_reading_citations s JOIN consolidado.leitura l ON l.id_leitura = s.id_leitura"),
}
_TABLE_OF = {"afirmacao": "case_ai_reading_assertions", "ato": "case_ai_reading_acts", "leitura_processo_citado": "case_ai_reading_citations"}
# The proof columns came with version 7 of the AI tables; a base still at 6 (refreshed without passing through ai-reading) reads them as empty.
_PROOF = (("prova", "''"), ("contexto", "''"), ("prova_conferida", "0"))


def load_readings(source: sqlite3.Connection, settings: ReadingSettings = DEFAULT_READING_SETTINGS, corrections: Path | None = None) -> int:
    _load_reference(source)
    if table_exists(source, "case_ai_readings"):
        source.execute(_READINGS_SQL.format(category_proof=_columns_or_empty(source, "case_ai_readings", "r",
                                                                              (("categoria_prova", "''"), ("categoria_prova_conferida", "0")))))
        source.execute(_CURRENT_SQL, (settings.prompt_version, settings.prompt_version, settings.model, settings.model, settings.model, settings.effort,
                                      settings.effort))
        _mark_executions(source)
        for table, select in _LISTS.items():
            proof = _columns_or_empty(source, _TABLE_OF[table], "s", _PROOF)
            page_and_segment = _columns_or_empty(source, _TABLE_OF[table], "s", (("pagina", "0"), ("trecho", "''")))
            source.execute(f"INSERT INTO consolidado.{table} {select.format(proof=proof, page_and_segment=page_and_segment)}")
        _load_parties(source)
        _load_representation(source)
    if corrections is not None and corrections.is_file():
        _load_corrections(source, corrections)
    return source.execute("SELECT COUNT(*) FROM consolidado.leitura").fetchone()[0]


def _mark_executions(source: sqlite3.Connection) -> None:
    """One ``execucao`` per way of reading (prompt, model used, effort, commit): the pilot's comparisons group by it."""
    rows = source.execute("SELECT DISTINCT r.prompt_version, r.modelo_usado, r.esforco, r.git_commit, r.code_modified, r.importado_em FROM case_ai_readings r").fetchall()
    seen: set[str] = set()
    for prompt, model, effort, commit, modified, imported_at in rows:
        execution = "leitura-" + hashlib.sha256("|".join((prompt, model, effort, commit, str(modified))).encode("utf-8")).hexdigest()[:12]
        if execution not in seen:
            seen.add(execution)
            source.execute("INSERT OR IGNORE INTO consolidado.execucao (id_execucao, metodo, git_commit, code_modified, logic_hash, dictionaries_hash, model_id, model_label,"
                           " effort, runner_version, prompt_version, executed_at, schema_version, modelo_usado) VALUES (?, 'llm', ?, ?, '', '', ?, ?, ?, '', ?, ?, '', ?)",
                           (execution, commit, modified, model, model, effort, prompt, imported_at, model))
        source.execute("UPDATE consolidado.leitura SET id_execucao = ? WHERE id_leitura IN (SELECT id_leitura FROM case_ai_readings WHERE prompt_version = ?"
                       " AND modelo_usado = ? AND esforco = ? AND git_commit = ? AND code_modified = ?)", (execution, prompt, model, effort, commit, modified))


def _columns_or_empty(source: sqlite3.Connection, table: str, alias: str, columns: tuple[tuple[str, str], ...]) -> str:
    present = {row[1] for row in source.execute(f"PRAGMA table_info({table})")}
    return ", ".join(f"{alias}.{name}" if name in present else empty for name, empty in columns)


def _load_parties(source: sqlite3.Connection) -> None:
    extra = _columns_or_empty(source, "case_ai_reading_parties", "s", (("trecho", "''"), *_PROOF))
    rows = source.execute("SELECT l.id_case, l.id_sei_process, l.id_sei_document, s.nome, s.papel, s.cnpj, s.habilitacao, s.pagina, s.verificado, l.id_leitura,"
                          f" {extra} FROM case_ai_reading_parties s JOIN consolidado.leitura l ON l.id_leitura = s.id_leitura").fetchall()
    source.executemany("INSERT INTO consolidado.parte_citada VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       [(r[0], r[1], r[2], r[3], name_key(r[3]), r[4], cnpj_root(r[5]), r[6], r[7], r[8], r[9], *r[10:]) for r in rows])


def _load_representation(source: sqlite3.Connection) -> None:
    """Firms and consultancies are matched to the dictionary by key here, never in the prompt: a growing dictionary asks for no reread (5.2)."""
    dictionary = _dictionary_by_key(source)
    extra = _columns_or_empty(source, "case_ai_reading_representation", "s", (("trecho", "''"), *_PROOF))
    rows = source.execute("SELECT l.id_case, l.id_sei_process, l.id_sei_document, s.parte, s.escritorio, s.advogado, s.oab, s.consultoria, s.consultor, s.pagina,"
                          f" s.verificado, l.id_leitura, {extra} FROM case_ai_reading_representation s JOIN consolidado.leitura l ON l.id_leitura = s.id_leitura").fetchall()
    out = []
    for case, process, document, party, firm, lawyer, oab, consultancy, consultant, page, checked, reading, *proof in rows:
        for entity, kind, person, person_oab in ((firm, "escritorio_de_direito", lawyer, oab), (consultancy, "consultoria_economica", consultant, "")):
            if not (entity or person):
                continue
            known = dictionary.get(name_key(entity), "")
            out.append((case, process, document, party, name_key(party), known or entity, name_key(entity), kind, person, person_oab,
                        "dicionario" if known else "documento", page, checked, reading, *proof))
    source.executemany("INSERT INTO consolidado.representacao VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", out)


def _dictionary_by_key(source: sqlite3.Connection) -> dict[str, str]:
    if not table_exists(source, "case_timeline_entities"):
        return {}
    keys: dict[str, str] = {}
    for name, aliases in source.execute("SELECT name, aliases FROM case_timeline_entities"):
        for spelling in (name, *(alias for alias in str(aliases or "").split("|") if alias.strip())):
            keys.setdefault(name_key(spelling), name)
    keys.pop("", None)
    return keys


def _load_corrections(source: sqlite3.Connection, path: Path) -> None:
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter=";")
        if tuple(reader.fieldnames or ()) != CORRECTIONS_COLUMNS:
            raise ValueError(f"{path.name}: colunas esperadas {';'.join(CORRECTIONS_COLUMNS)}")
        rows = [row for row in reader if row["processo"].strip()]
    for row in rows:
        # A person is the proof: who and why go in trecho and contexto; prova stays empty, since nothing was copied from a document.
        source.execute("INSERT INTO consolidado.afirmacao SELECT id_case, id_sei_process, '', ?, '', 'pessoa', ?, ?, 0, ?, 1, 'humano', '', '', ?, 0"
                       " FROM consolidado.processo WHERE id_sei_process = ?",
                       (row["data"], row["campo"], row["valor"], f"{row['autor']}: {row['motivo']}", row["motivo"], row["processo"].strip()))


def _load_reference(source: sqlite3.Connection) -> None:
    for path, table in ((RULES_CSV, "regra_agregacao"), (INVARIANTS_CSV, "invariante")):
        with path.open(encoding="utf-8", newline="") as handle:
            rows = [tuple(row) for row in csv.reader(handle, delimiter=";")][1:]
        source.executemany(f"INSERT INTO consolidado.{table} VALUES ({', '.join('?' * len(rows[0]))})", rows)
