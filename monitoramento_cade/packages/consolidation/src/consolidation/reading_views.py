"""Views over the readings: the state of a case at any date is a deterministic query, not a call to the model (plan, 3.3, 5.7.3 and 5.8).

- ``invariante_violacao``: the legal invariants of Lei 12.529/2011, one labelling function each (the rules are in ``invariantes.csv``);
  a ``rejeicao`` drops the value before any aggregation, a ``lacuna`` marks a missing transition piece (collection gap or secrecy, 5.7.5);
- ``afirmacao_vigente`` and ``ato_vigente``: what counts (a proven segment, the current reading or a person, not rejected by an invariant);
- ``caso_campo_historico``, ``caso_campo_vigente``, ``caso_campo_conflito``, ``caso_linha_do_tempo``: history, current value by the rule of
  ``regra_agregacao``, same-level disagreements and the dated acts;
- ``conferencia_regra_leitura``: the builder's rules as a check of the readings (rite, outcome, complexity of the same document);
- ``uso_por_documento``, ``uso_por_processo``, ``uso_por_familia``, ``uso_por_execucao``, ``rendimento_por_campo``, ``invariante_desempenho``.

What counts is what is proved (``reading_schema.proved``): an item whose proof is not in the segment it cites stays in its table, to be seen,
and out of every view that makes a value of the case.
"""

from consolidation.reading_schema import proved

INVARIANT_SQL = {
    "sg_decide_o_que_cabe_ao_tribunal": """SELECT a.id_case, a.id_sei_process, a.id_sei_document, a.id_leitura, a.campo, a.valor FROM afirmacao a
        WHERE a.campo = 'decisao_resultado' AND a.orgao = 'sg' AND a.valor IN ('aprovado_com_restricoes', 'reprovado', 'aprovado_com_acc')""",
    "condenacao_em_pp_ou_ia": """SELECT a.id_case, a.id_sei_process, a.id_sei_document, a.id_leitura, a.campo, a.valor FROM afirmacao a
        JOIN processo p ON p.id_sei_process = a.id_sei_process WHERE a.campo = 'decisao_resultado' AND a.valor = 'condenacao' AND p.case_class IN ('PP', 'IA')""",
    "complexidade_fora_da_sg_em_ac": """SELECT a.id_case, a.id_sei_process, a.id_sei_document, a.id_leitura, a.campo, a.valor FROM afirmacao a
        WHERE a.campo = 'declarado_complexo' AND a.metodo = 'llm' AND (a.familia <> 'ac' OR a.orgao <> 'sg')""",
    "tcc_em_ac": """SELECT a.id_case, a.id_sei_process, a.id_sei_document, a.id_leitura, a.campo, a.valor FROM afirmacao a
        WHERE a.familia = 'ac' AND a.campo = 'decisao_resultado' AND a.valor = 'tcc_homologado'""",
    "acc_fora_de_ac": """SELECT a.id_case, a.id_sei_process, a.id_sei_document, a.id_leitura, a.campo, a.valor FROM afirmacao a
        WHERE a.familia = 'condutas' AND a.campo = 'decisao_resultado' AND a.valor = 'aprovado_com_acc'""",
    "emenda_determinada_mais_de_uma_vez": """SELECT id_case, MIN(id_sei_process), '', '', 'ato', 'emenda_determinada' FROM ato_vigente
        WHERE ato = 'emenda_determinada' GROUP BY id_case HAVING COUNT(DISTINCT id_sei_document) > 1""",
    "tribunal_sem_peca_de_transicao": """SELECT t.id_case, MIN(t.id_sei_process), '', '', 'ato', 'julgamento_tribunal' FROM ato_vigente t
        JOIN processo p ON p.id_sei_process = t.id_sei_process
        WHERE p.case_class = 'AC' AND t.ato IN ('distribuicao_relator', 'julgamento_tribunal')
          AND NOT EXISTS (SELECT 1 FROM ato_vigente x WHERE x.id_case = t.id_case AND x.ato IN ('impugnacao_sg', 'recurso_de_terceiro', 'avocacao'))
        GROUP BY t.id_case""",
    "pa_julgado_sem_peca_inaugural_ou_relatorio": """SELECT t.id_case, MIN(t.id_sei_process), '', '', 'ato', 'julgamento_tribunal' FROM ato_vigente t
        JOIN processo p ON p.id_sei_process = t.id_sei_process
        WHERE p.case_class = 'PA' AND t.ato = 'julgamento_tribunal'
          AND (NOT EXISTS (SELECT 1 FROM ato_vigente x WHERE x.id_case = t.id_case AND x.ato = 'instauracao_pa')
               OR NOT EXISTS (SELECT 1 FROM ato_vigente x WHERE x.id_case = t.id_case AND x.ato = 'relatorio_sg_art_74'))
        GROUP BY t.id_case""",
}

_VIGENTE_READING = "(a.metodo <> 'llm' OR EXISTS (SELECT 1 FROM leitura l WHERE l.id_leitura = a.id_leitura AND l.vigente = 1))"
_ORDER = "CASE WHEN a.metodo = 'humano' THEN 0 ELSE 1 END, CASE WHEN r.regra = 'decisoria' THEN -a.nivel_orgao ELSE 0 END"
_DATE_ORDER = ("CASE WHEN a.document_date = '' THEN 1 ELSE 0 END, CASE WHEN r.regra = 'primeira' THEN a.document_date END,"
               " CASE WHEN r.regra <> 'primeira' THEN a.document_date END DESC")


def _invariants_view() -> str:
    parts = [f"SELECT '{name}' AS id_regra, v.* FROM ({sql}) AS v" for name, sql in INVARIANT_SQL.items()]
    columns = "id_regra, id_case, id_sei_process, id_sei_document, id_leitura, campo, valor"
    return f"CREATE VIEW invariante_violacao ({columns}) AS\n" + "\nUNION ALL\n".join(parts) + ";\n"


READING_VIEWS_DDL = f"""
CREATE VIEW ato_vigente AS
SELECT a.* FROM ato a JOIN leitura l ON l.id_leitura = a.id_leitura WHERE {proved("a")} AND l.vigente = 1;
""" + _invariants_view() + f"""
CREATE VIEW afirmacao_vigente AS
SELECT a.*, CASE a.orgao WHEN 'tribunal' THEN 2 WHEN 'sg' THEN 1 ELSE 0 END AS nivel_orgao
FROM afirmacao a
WHERE {proved("a")} AND {_VIGENTE_READING}
  AND NOT EXISTS (SELECT 1 FROM invariante_violacao v JOIN invariante i ON i.id_regra = v.id_regra
                  WHERE i.tipo = 'rejeicao' AND v.id_leitura = a.id_leitura AND v.campo = a.campo AND v.valor = a.valor);

CREATE VIEW caso_campo_historico AS
SELECT id_case, id_sei_process, id_sei_document, document_date, campo, valor, orgao, metodo, id_leitura,
       LAG(valor) OVER (PARTITION BY id_case, campo ORDER BY document_date, id_sei_document) AS valor_anterior
FROM afirmacao_vigente;

CREATE VIEW caso_campo_candidato AS
SELECT a.*, r.regra,
       RANK() OVER (PARTITION BY a.id_case, a.campo ORDER BY {_ORDER}, {_DATE_ORDER}) AS nivel,
       ROW_NUMBER() OVER (PARTITION BY a.id_case, a.campo ORDER BY {_ORDER}, {_DATE_ORDER}, a.id_sei_document DESC) AS ordem
FROM afirmacao_vigente a JOIN regra_agregacao r ON r.campo = a.campo
WHERE r.regra IN ('primeira', 'ultima', 'decisoria') AND NOT (r.regra = 'decisoria' AND a.valor = 'embargos_julgados');

CREATE VIEW caso_campo_vigente AS
SELECT id_case, campo, regra, valor, id_sei_process, id_sei_document, document_date, metodo, id_leitura FROM caso_campo_candidato WHERE ordem = 1
UNION ALL
SELECT t.id_case, r.campo, r.regra, 'sim', MIN(t.id_sei_process), MIN(t.id_sei_document), MIN(t.data), 'llm', MIN(t.id_leitura)
FROM regra_agregacao r JOIN ato_vigente t ON t.ato = r.ato_exigido
WHERE r.regra = 'qualquer_ato' AND NOT EXISTS (SELECT 1 FROM afirmacao h WHERE h.metodo = 'humano' AND h.id_case = t.id_case AND h.campo = r.campo)
GROUP BY t.id_case, r.campo
UNION ALL
SELECT h.id_case, h.campo, r.regra, h.valor, h.id_sei_process, h.id_sei_document, h.document_date, h.metodo, h.id_leitura  -- a person wins over the act too
FROM afirmacao h JOIN regra_agregacao r ON r.campo = h.campo
WHERE h.metodo = 'humano' AND r.regra = 'qualquer_ato'
  AND h.document_date = (SELECT MAX(x.document_date) FROM afirmacao x WHERE x.metodo = 'humano' AND x.id_case = h.id_case AND x.campo = h.campo);

CREATE VIEW caso_campo_conflito AS
SELECT id_case, campo, regra, COUNT(DISTINCT valor) AS valores, MIN(valor) AS um_valor, MAX(valor) AS outro_valor, MIN(id_sei_document) AS um_documento,
       MAX(id_sei_document) AS outro_documento, 'mesmo_nivel' AS motivo
FROM caso_campo_candidato WHERE nivel = 1 GROUP BY id_case, campo, regra HAVING COUNT(DISTINCT valor) > 1
UNION ALL
SELECT a.id_case, a.campo, r.regra, 1, a.valor, a.valor, MIN(a.id_sei_document), MAX(a.id_sei_document), 'sem_ato_que_prove'
FROM afirmacao_vigente a JOIN regra_agregacao r ON r.campo = a.campo
WHERE r.regra = 'qualquer_ato' AND a.metodo = 'llm' AND NOT EXISTS (SELECT 1 FROM ato_vigente t WHERE t.id_case = a.id_case AND t.ato = r.ato_exigido)
  AND NOT EXISTS (SELECT 1 FROM afirmacao h WHERE h.metodo = 'humano' AND h.id_case = a.id_case AND h.campo = a.campo)
GROUP BY a.id_case, a.campo, r.regra, a.valor;

CREATE VIEW caso_linha_do_tempo AS
SELECT t.id_case, t.id_sei_process, COALESCE(NULLIF(t.data, ''), l.document_date) AS data, t.data = '' AS data_do_documento, t.ato, t.orgao,
       t.orgao_emissor, t.id_sei_document, t.pagina, t.trecho, t.id_leitura,
       ROW_NUMBER() OVER (PARTITION BY t.id_case ORDER BY COALESCE(NULLIF(t.data, ''), l.document_date), t.id_sei_document, t.id_leitura) AS ordem
FROM ato_vigente t JOIN leitura l ON l.id_leitura = t.id_leitura;

CREATE VIEW conferencia_regra_leitura AS
SELECT f.id_sei_process, f.id_sei_document, c.campo, c.valor_regra, a.valor AS valor_leitura, a.valor = c.valor_regra AS concorda
FROM ficha_documento f
JOIN (SELECT id_sei_process, id_sei_document, 'rito' AS campo, rito AS valor_regra FROM ficha_documento WHERE rito <> '' AND rito_basis <> 'pedido'
      UNION ALL SELECT id_sei_process, id_sei_document, 'decisao_resultado', resultado FROM ficha_documento WHERE resultado <> ''
      UNION ALL SELECT id_sei_process, id_sei_document, 'declarado_complexo', complexidade FROM ficha_documento WHERE complexidade <> '') c
  ON c.id_sei_process = f.id_sei_process AND c.id_sei_document = f.id_sei_document
JOIN afirmacao_vigente a ON a.id_sei_process = f.id_sei_process AND a.id_sei_document = f.id_sei_document AND a.campo = c.campo;
"""

_USE_COLUMNS = """COUNT(*) AS chamadas, SUM(tokens_entrada) AS tokens_entrada, SUM(tokens_cache_criado_5m + tokens_cache_criado_1h) AS tokens_cache_criado,
       SUM(tokens_cache_lido) AS tokens_cache_lido, SUM(tokens_saida) AS tokens_saida, SUM(tokens_raciocinio) AS tokens_raciocinio,
       SUM(caracteres_texto_documento) AS caracteres_texto, SUM(custo_usd) AS custo_usd, SUM(duracao_ms) AS duracao_ms,
       1.0 * SUM(tokens_cache_lido) / NULLIF(SUM(tokens_entrada + tokens_cache_criado_5m + tokens_cache_criado_1h + tokens_cache_lido), 0) AS acerto_do_cache,
       SUM(1 - esquema_ok) AS fora_do_esquema, SUM(trechos_pedidos - trechos_validos) AS trechos_invalidos"""

USE_VIEWS_DDL = f"""
CREATE VIEW uso_por_documento AS SELECT id_sei_process, id_sei_document, document_kind, familia, nivel, {_USE_COLUMNS} FROM leitura
GROUP BY id_sei_process, id_sei_document, document_kind, familia, nivel;
CREATE VIEW uso_por_processo AS SELECT id_sei_process, COUNT(DISTINCT id_sei_document) AS documentos, {_USE_COLUMNS} FROM leitura GROUP BY id_sei_process;
CREATE VIEW uso_por_familia AS SELECT familia, COUNT(DISTINCT id_sei_process) AS processos, COUNT(DISTINCT id_sei_document) AS documentos, {_USE_COLUMNS}
FROM leitura GROUP BY familia;
CREATE VIEW uso_por_execucao AS
WITH uso AS (SELECT id_execucao, prompt_version, modelo_usado, esforco, COUNT(DISTINCT schema_version) AS esquemas, {_USE_COLUMNS}
             FROM leitura GROUP BY id_execucao, prompt_version, modelo_usado, esforco),
     validas AS (SELECT x.id_execucao, COUNT(*) AS n FROM afirmacao a JOIN leitura x ON x.id_leitura = a.id_leitura  -- every arm, current or not
                 WHERE {proved("a")} AND NOT EXISTS (SELECT 1 FROM invariante_violacao v JOIN invariante i ON i.id_regra = v.id_regra
                                                        WHERE i.tipo = 'rejeicao' AND v.id_leitura = a.id_leitura AND v.campo = a.campo AND v.valor = a.valor)
                 GROUP BY x.id_execucao)
SELECT u.*, COALESCE(v.n, 0) AS afirmacoes_validas, u.custo_usd / NULLIF(v.n, 0) AS custo_por_afirmacao_valida  -- the cheap only pays if it yields (5.8)
FROM uso u LEFT JOIN validas v ON v.id_execucao = u.id_execucao;
CREATE VIEW rendimento_por_campo AS
SELECT a.campo, COUNT(*) AS propostas, SUM(a.verificado) AS com_trecho_valido, SUM(a.prova_conferida) AS com_prova_conferida,
       SUM(CASE WHEN EXISTS (SELECT 1 FROM invariante_violacao v WHERE v.id_leitura = a.id_leitura AND v.campo = a.campo AND v.valor = a.valor) THEN 1 ELSE 0 END)
           AS rejeitadas_por_invariante,
       SUM(CASE WHEN EXISTS (SELECT 1 FROM afirmacao h WHERE h.metodo = 'humano' AND h.id_case = a.id_case AND h.campo = a.campo AND h.valor <> a.valor)
           THEN 1 ELSE 0 END) AS corrigidas_por_pessoa
FROM afirmacao a WHERE a.metodo = 'llm' GROUP BY a.campo;
CREATE VIEW invariante_desempenho AS
SELECT i.id_regra, i.tipo, i.artigo,
       (SELECT COUNT(DISTINCT id_case) FROM leitura WHERE vigente = 1) AS casos_lidos,
       (SELECT COUNT(*) FROM invariante_violacao v WHERE v.id_regra = i.id_regra) AS disparos,
       (SELECT COUNT(DISTINCT v.id_case) FROM invariante_violacao v WHERE v.id_regra = i.id_regra) AS casos_com_disparo,
       NULL AS disparos_confirmados_como_erro  -- needs the gold standard of plan 5.9; until then a rule is judged by reading its firings
FROM invariante i;
"""
