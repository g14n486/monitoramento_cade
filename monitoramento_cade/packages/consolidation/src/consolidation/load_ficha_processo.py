"""The process ficha (plan, 3.4): the frontmatter is ``caso_campo_vigente`` pivoted, the lists and links come from the long tables, and the
observations are the conflicts and the legal invariants that fired. All by SQL, after the readings are loaded.

Every process of a case gets the case's values: the case is the unit the documents describe together (annexed processes share them).
"""

import sqlite3

from consolidation.reading_schema import proved

FICHA_FIELDS = ("objeto", "natureza_operacao", "setor", "origem_processo", "rito", "rito_convertido", "declarado_complexo", "fase_atual", "situacao",
                "decisao_resultado", "recomendacao_sg", "medida_preventiva")


def _field(name: str) -> str:
    return f"COALESCE((SELECT v.valor FROM consolidado.caso_campo_vigente v WHERE v.id_case = p.id_case AND v.campo = '{name}' LIMIT 1), '')"


_FICHA_SQL = f"""
INSERT INTO consolidado.ficha_processo
SELECT p.id_sei_process, p.id_case, p.case_class, {', '.join(_field(name) for name in FICHA_FIELDS)},
       (SELECT COUNT(DISTINCT l.id_sei_document) FROM consolidado.leitura l WHERE l.id_sei_process = p.id_sei_process AND l.vigente = 1),
       (SELECT COUNT(*) FROM consolidado.leitura l WHERE l.id_sei_process = p.id_sei_process),
       COALESCE((SELECT SUM(l.custo_usd) FROM consolidado.leitura l WHERE l.id_sei_process = p.id_sei_process), 0),
       (SELECT COUNT(*) FROM consolidado.caso_campo_conflito c WHERE c.id_case = p.id_case),
       '', '', ''
FROM consolidado.processo p
WHERE EXISTS (SELECT 1 FROM consolidado.leitura l WHERE l.id_case = p.id_case)
   OR EXISTS (SELECT 1 FROM consolidado.afirmacao a WHERE a.id_case = p.id_case)
"""
_LISTS_SQL = f"""
INSERT OR IGNORE INTO consolidado.ficha_lista (id_sei_process, lista, nome, nome_key)
SELECT f.id_sei_process, x.lista, x.nome, x.nome_key FROM consolidado.ficha_processo f JOIN (
    SELECT t.id_case, t.papel AS lista, MIN(t.nome) AS nome, t.nome_key FROM consolidado.parte_citada t JOIN consolidado.leitura l ON l.id_leitura = t.id_leitura
    WHERE {proved("t", "consolidado.")} AND l.vigente = 1 AND t.nome_key <> '' GROUP BY t.id_case, t.papel, t.nome_key
    UNION ALL
    SELECT r.id_case, r.entidade_tipo, MIN(r.entidade), r.entidade_key FROM consolidado.representacao r JOIN consolidado.leitura l ON l.id_leitura = r.id_leitura
    WHERE {proved("r", "consolidado.")} AND l.vigente = 1 AND r.entidade_key <> '' GROUP BY r.id_case, r.entidade_tipo, r.entidade_key
    UNION ALL
    SELECT r.id_case, 'pessoa', MIN(r.pessoa), LOWER(r.pessoa) FROM consolidado.representacao r JOIN consolidado.leitura l ON l.id_leitura = r.id_leitura
    WHERE {proved("r", "consolidado.")} AND l.vigente = 1 AND r.pessoa <> '' GROUP BY r.id_case, LOWER(r.pessoa)
    UNION ALL
    SELECT a.id_case, a.campo, MIN(a.valor), a.valor FROM consolidado.afirmacao_vigente a JOIN consolidado.regra_agregacao g ON g.campo = a.campo
    WHERE g.regra = 'uniao' GROUP BY a.id_case, a.campo, a.valor
) x ON x.id_case = f.id_case
"""
_LINKS_SQL = f"""
INSERT INTO consolidado.ficha_vinculo
SELECT f.id_sei_process, r.parte, COALESCE((SELECT MIN(t.papel) FROM consolidado.parte_citada t WHERE t.id_case = r.id_case AND t.nome_key = r.parte_key), ''),
       COALESCE((SELECT MIN(t.habilitacao) FROM consolidado.parte_citada t WHERE t.id_case = r.id_case AND t.nome_key = r.parte_key), ''),
       r.entidade, r.entidade_tipo, r.pessoa, r.oab, r.id_sei_document, r.origem
FROM consolidado.representacao r JOIN consolidado.leitura l ON l.id_leitura = r.id_leitura
JOIN consolidado.ficha_processo f ON f.id_case = r.id_case
WHERE {proved("r", "consolidado.")} AND l.vigente = 1
"""
_OBSERVATIONS_SQL = """
INSERT INTO consolidado.ficha_observacao
SELECT f.id_sei_process, 'conflito', c.campo || ': ' || c.um_valor || ' / ' || c.outro_valor || ' (' || c.motivo || ')', c.um_documento
FROM consolidado.caso_campo_conflito c JOIN consolidado.ficha_processo f ON f.id_case = c.id_case
UNION ALL
SELECT f.id_sei_process, v.id_regra, i.descricao || ' (' || i.artigo || ')', v.id_sei_document
FROM consolidado.invariante_violacao v JOIN consolidado.invariante i ON i.id_regra = v.id_regra JOIN consolidado.ficha_processo f ON f.id_case = v.id_case
"""


def load_ficha_processo(source: sqlite3.Connection) -> int:
    for sql in (_FICHA_SQL, _LISTS_SQL, _LINKS_SQL, _OBSERVATIONS_SQL):
        source.execute(sql)
    return source.execute("SELECT COUNT(*) FROM consolidado.ficha_processo").fetchone()[0]
