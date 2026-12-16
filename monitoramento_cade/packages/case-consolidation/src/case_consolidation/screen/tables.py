"""Write the screen tables (``tela_*``) into the consolidated base, as the last step of ``build``.

They are written into the file being built, before it is renamed over the previous base: a dashboard reading the base never
sees them half-written. The case rows and the report are computed in Python from ``painel_caso`` and its lists; the dossier
tables are copied from the ``painel_*`` views by SQL, with the category label and the redaction of the movements registered as
SQL functions, so a base with millions of movements is written without holding them in memory.
"""

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone

from case_consolidation.screen.case_rows import case_row, name_rows
from case_consolidation.screen.report_actors import actor_sections
from case_consolidation.screen.report_cases import case_sections
from case_consolidation.screen.schema import SCREEN_CONTRACT, SCREEN_INDEXES_DDL, SCREEN_TABLES_DDL
from case_consolidation.screen.snapshot import ScreenCase, read_cases, read_meetings
from case_consolidation.screen.text import redact_movement

__all__ = ["SCREEN_CONTRACT", "ScreenSummary", "write_screen_tables"]

CATEGORY_LABELS = {
    "peca_inicial": "Peça inicial", "manifestacao_das_partes": "Manifestação das partes", "parecer": "Parecer", "parecer_economico": "Parecer econômico",
    "nota_tecnica": "Nota técnica", "decisao": "Decisão", "acordo": "Acordo", "despacho": "Despacho", "diligencia": "Diligência / Ofício",
    "reuniao": "Reunião", "publicacao": "Publicação", "certidao": "Certidão", "representacao_processual": "Representação processual",
    "expediente": "Expediente", "nao_classificado": "Não classificado",
}

_DOSSIER_SQL = """
INSERT INTO tela_documento (processo, sei, titulo, tipo, categoria, data, unidade, papel_do_autor, situacao_do_texto, url)
SELECT processo, sei, titulo, tipo, rotulo_da_categoria(categoria), data, unidade, papel_do_autor, situacao_do_texto, documento_url FROM painel_documento;
INSERT INTO tela_andamento (processo, ordem, data, unidade, unidade_nome, categoria, descricao, sei)
SELECT processo, ordem, data, unidade, unidade_nome, categoria, andamento_sem_dados_pessoais(descricao), NULLIF(id_sei_document, '') FROM painel_andamento;
INSERT INTO tela_etapa (processo, ordem, titulo, orgao, descricao, data, situacao, base, unidade, sei)
SELECT processo, ordem, etapa, orgao, descricao, alcancada_em, CASE WHEN alcancada_em IS NULL THEN 'sem_registro' ELSE 'alcancada' END, base,
       NULLIF(unidade, ''), NULLIF(id_sei_document, '') FROM painel_etapa;
INSERT INTO tela_evento (processo, tipo, data, atributo, valor, sei, pagina, trecho, forca)
SELECT processo, tipo, data, atributo, valor, NULLIF(id_sei_document, ''), pagina, trecho, forca_da_prova FROM painel_evento;
INSERT INTO tela_custo_ia SELECT id_execucao, prompt_version, modelo_usado, esforco, chamadas, tokens_entrada, tokens_cache_lido, tokens_saida, custo_usd,
       acerto_do_cache, afirmacoes_validas, custo_por_afirmacao_valida FROM uso_por_execucao;
"""


@dataclass(frozen=True, slots=True)
class ScreenSummary:
    cases: int
    report_entries: int


def write_screen_tables(consolidated: sqlite3.Connection) -> ScreenSummary:
    consolidated.executescript(SCREEN_TABLES_DDL)
    cases = _sorted_cases(consolidated)
    extracted_on = _last_page_read(consolidated)
    _write_cases(consolidated, cases)
    entries = _write_report(consolidated, cases, extracted_on)
    _write_dossiers(consolidated)
    _write_meta(consolidated, extracted_on)
    consolidated.executescript(SCREEN_INDEXES_DDL + "ANALYZE;")
    return ScreenSummary(len(cases), entries)


def _sorted_cases(consolidated: sqlite3.Connection) -> list[ScreenCase]:
    cases = read_cases(consolidated)
    return [cases[number] for number in sorted(cases)]


def _write_cases(consolidated: sqlite3.Connection, cases: list[ScreenCase]) -> None:
    consolidated.executemany("INSERT INTO tela_caso VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (case_row(case) for case in cases))
    consolidated.executemany("INSERT INTO tela_caso_nome (tipo, nome, processo) VALUES (?,?,?)", (row for case in cases for row in name_rows(case)))


def _write_report(consolidated: sqlite3.Connection, cases: list[ScreenCase], extracted_on: str) -> int:
    sections = {**case_sections(cases, extracted_on), **actor_sections(cases, read_meetings(consolidated))}
    rows = [(section, order, label, json.dumps(value, ensure_ascii=False, separators=(",", ":")))
            for section, entries in sections.items() for order, (label, value) in enumerate(entries.items())]
    consolidated.executemany("INSERT INTO tela_relatorio (secao, ordem, rotulo, valor) VALUES (?,?,?,?)", rows)
    return len(rows)


def _write_dossiers(consolidated: sqlite3.Connection) -> None:
    consolidated.create_function("rotulo_da_categoria", 1, lambda category: CATEGORY_LABELS.get(category, category), deterministic=True)
    consolidated.create_function("andamento_sem_dados_pessoais", 1, lambda text: redact_movement(text) if text else text, deterministic=True)
    consolidated.executescript(_DOSSIER_SQL)


def _write_meta(consolidated: sqlite3.Connection, extracted_on: str) -> None:
    written_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    consolidated.executemany("INSERT INTO tela_meta (chave, valor) VALUES (?,?)",
                             [("contrato", SCREEN_CONTRACT), ("data_extracao", extracted_on), ("gerado_em", written_at)])


def _last_page_read(consolidated: sqlite3.Connection) -> str:
    """The day the collector last read a process page: the date the data is as of."""
    last = consolidated.execute("SELECT MAX(pagina_lida_em) FROM processo").fetchone()[0]
    return (last or "")[:10]
