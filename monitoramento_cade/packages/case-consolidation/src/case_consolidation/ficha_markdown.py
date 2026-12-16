"""``ficha.md`` of each process, for people (plan, 3.6): written from the consolidated base in the layout of the research fichas (frontmatter,
Síntese, three tables, Observações), with links to the SEI. Never edited by hand: ``case-consolidation fichas`` writes it again.
"""

import json
import re
import sqlite3
from pathlib import Path

from case_consolidation.load_ficha_processo import FICHA_FIELDS


_TABLE_1_SQL = """
SELECT parte, papel, habilitacao, CASE WHEN entidade_tipo = 'escritorio_de_direito' THEN entidade ELSE '' END,
       CASE WHEN entidade_tipo = 'escritorio_de_direito' THEN pessoa ELSE '' END, oab, CASE WHEN entidade_tipo = 'consultoria_economica' THEN entidade ELSE '' END,
       CASE WHEN entidade_tipo = 'consultoria_economica' THEN pessoa ELSE '' END, id_sei_document
FROM ficha_vinculo WHERE id_sei_process = ? ORDER BY parte, entidade_tipo DESC, entidade, pessoa
"""


def ficha_path(folder: Path, process: str) -> Path:
    return folder / re.sub(r"[^\w.-]", "_", process) / "ficha.md"


def write_fichas(consolidated: sqlite3.Connection, folder: Path, produced_at: str) -> int:
    consolidated.row_factory = sqlite3.Row
    fichas = consolidated.execute("SELECT * FROM ficha_processo ORDER BY id_sei_process").fetchall()
    for ficha in fichas:
        path = ficha_path(folder, ficha["id_sei_process"])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render_ficha(consolidated, ficha, produced_at), encoding="utf-8")
    return len(fichas)


def render_ficha(consolidated: sqlite3.Connection, ficha: sqlite3.Row, produced_at: str) -> str:
    process = ficha["id_sei_process"]
    lines = ["---", f"processo: {process}", f"classe: {ficha['case_class'] or 'desconhecida'}"]
    lines += [f"{name}: {_yaml(ficha[name])}" for name in FICHA_FIELDS]
    lines += [f"documentos_lidos: {ficha['documentos_lidos']}", f"conflitos: {ficha['conflitos']}", f"gerada_em: {produced_at}",
              "gerada_por: case-consolidation fichas (SQL sobre as leituras vigentes; não editar à mão)", "---", "", f"# Processo {process}", "",
              "## Síntese", "", ficha["sintese"] or "_Ainda não gerada: a chamada curta sobre os fatos consolidados (plano, seção 3.5) está pendente._", ""]
    lines += _table("Tabela 1. Partes e representação", ("Parte", "Papel", "Habilitação", "Escritório", "Advogado", "OAB", "Consultoria", "Consultor", "SEI"),
                    consolidated.execute(_TABLE_1_SQL, (process,)))
    lines += _table("Tabela 2. Documentos", ("SEI", "Data", "Tipo", "Categoria", "Descrição"),
                    consolidated.execute("SELECT id_sei_document, document_date, document_kind, categoria, descricao FROM leitura"
                                         " WHERE id_sei_process = ? AND vigente = 1 AND pedaco = 1 ORDER BY document_date, id_sei_document", (process,)))
    lines += _table("Tabela 3. Cronologia", ("Data", "Ato", "Órgão", "SEI", "Página"),
                    consolidated.execute("SELECT data, ato, orgao, id_sei_document, pagina FROM caso_linha_do_tempo WHERE id_case = ? ORDER BY ordem",
                                         (ficha["id_case"],)))
    observations = consolidated.execute("SELECT tipo, texto, id_sei_document FROM ficha_observacao WHERE id_sei_process = ? ORDER BY tipo, texto", (process,)).fetchall()
    lines += ["## Observações", ""] + ([f"- **{o['tipo']}**: {o['texto']}" + (f" (SEI {o['id_sei_document']})" if o["id_sei_document"] else "") for o in observations]
                                       or ["Nenhum conflito nem invariante legal disparado."]) + [""]
    return "\n".join(lines)


def _table(title: str, header: tuple[str, ...], rows) -> list[str]:
    body = [f"| {' | '.join(_cell(value) for value in row)} |" for row in rows]
    return [f"## {title}", ""] + ([f"| {' | '.join(header)} |", f"|{'---|' * len(header)}", *body] if body else ["Nada lido ainda."]) + [""]


def _cell(value: object) -> str:
    return str(value if value is not None else "").replace("|", "/").replace("\n", " ")


def _yaml(value: object) -> str:
    return json.dumps(str(value or ""), ensure_ascii=False)
