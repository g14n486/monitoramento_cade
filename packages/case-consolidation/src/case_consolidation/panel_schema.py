"""What a dashboard reads, one view per thing it shows, keyed by the number of the case's principal process (``processo``).

The views name their columns as the dashboard of monitoramento_cade_dashboard names the fields of a case record, so a publishing step
only has to read them. What no source says is NULL, never 0 or false: the deadline status, whether a third party took part
(no role says it yet), the summary. A count or a duration is given only where it is known.
"""

from case_consolidation.evidence_vocabulary import DATE_OF_COLLECTION, DEE_UNIT, UNIT_TRANSFER

PANEL_DDL = f"""
CREATE VIEW painel_caso AS
SELECT c.id_sei_process_principal AS processo, c.id_case, c.case_class AS classe, c.rito, c.opened_on AS data_autuacao,
       CAST(SUBSTR(c.opened_on, 1, 4) AS INTEGER) AS ano,
       c.situacao, c.situacao_basis,
       CASE c.situacao WHEN 'encerrado' THEN 'Encerrado' WHEN 'em_tramitacao' THEN 'Em tramitação' ELSE 'Sem prova de encerramento' END AS status,
       c.closed_on AS data_encerramento, c.dias_ate_encerramento AS duracao_dias,
       (SELECT r.document_date FROM caso_resultado r WHERE r.id_case = c.id_case AND r.ordem_desc = 1
        ORDER BY r.document_date DESC, r.id_sei_document DESC LIMIT 1) AS data_decisao,
       (SELECT r.resultado FROM caso_resultado r WHERE r.id_case = c.id_case AND r.ordem_desc = 1
        ORDER BY r.document_date DESC, r.id_sei_document DESC LIMIT 1) AS resultado,
       CASE WHEN c.complexidade = 'sim' THEN 1 END AS declarado_complexo,
       CASE WHEN EXISTS (SELECT 1 FROM processo p JOIN processo_andamento a ON a.id_sei_process = p.id_sei_process
                         WHERE p.id_case = c.id_case AND a.unidade = '{DEE_UNIT}')
              OR EXISTS (SELECT 1 FROM ficha_documento f WHERE f.id_case = c.id_case AND f.author_role = 'dee') THEN 1 ELSE 0 END AS dee,
       CAST(NULL AS INTEGER) AS tem_terceiro_interessado,  -- no party role says "terceiro interessado" yet
       CAST(NULL AS TEXT) AS status_prazo,                 -- the legal deadline is not computed (P-24)
       CAST(NULL AS INTEGER) AS no_prazo,
       CAST(NULL AS TEXT) AS resumo,                       -- no summary is written from the documents
       pr.url AS processo_url, c.document_count AS n_documentos, c.ultimo_andamento_em, c.ultimo_andamento_unidade
FROM caso c JOIN processo pr ON pr.id_sei_process = c.id_sei_process_principal;
-- The lists of a case, one name per row: lista is partes, escritorios, consultorias or setores (the sector the edital declares;
-- the CNAEs of the parties are in processo_cnae, not here).
CREATE VIEW painel_caso_lista AS
SELECT c.id_sei_process_principal AS processo, 'partes' AS lista, pa.party_name AS nome
FROM caso c JOIN processo p ON p.id_case = c.id_case JOIN parte pa ON pa.id_sei_process = p.id_sei_process
UNION
SELECT c.id_sei_process_principal, 'escritorios', cp.entity_name
FROM caso c JOIN caso_participacao cp ON cp.id_case = c.id_case WHERE cp.relation = 'representacao' AND cp.entity_name <> ''
UNION
SELECT c.id_sei_process_principal, 'consultorias', cp.entity_name
FROM caso c JOIN caso_participacao cp ON cp.id_case = c.id_case WHERE cp.relation = 'assessoria_economica' AND cp.entity_name <> ''
UNION
SELECT c.id_sei_process_principal, 'setores', pc.cnae
FROM caso c JOIN processo p ON p.id_case = c.id_case JOIN processo_cnae pc ON pc.id_sei_process = p.id_sei_process
WHERE pc.origem = 'declarado_no_edital';
CREATE VIEW painel_documento AS
SELECT c.id_sei_process_principal AS processo, f.id_sei_process AS processo_origem, f.id_sei_document AS sei, f.document_type AS titulo,
       f.document_kind AS tipo, COALESCE(k.categoria, 'nao_classificado') AS categoria, f.document_date AS data,
       CASE WHEN f.approving_unit <> '' THEN f.approving_unit ELSE f.drafting_unit END AS unidade, f.author_role AS papel_do_autor,
       f.text_status AS situacao_do_texto, f.url AS documento_url
FROM ficha_documento f JOIN caso c ON c.id_case = f.id_case LEFT JOIN categoria_documento k ON k.document_kind = f.document_kind;
-- The movements of every process of the case, without the transfers between units (they stay in processo_andamento).
CREATE VIEW painel_andamento AS
SELECT c.id_sei_process_principal AS processo, a.id_sei_process AS processo_origem, a.ordem, a.ocorrido_em AS data, a.unidade, a.unidade_nome,
       a.categoria, a.descricao, a.id_sei_document
FROM processo_andamento a JOIN processo p ON p.id_sei_process = a.id_sei_process JOIN caso c ON c.id_case = p.id_case
WHERE a.categoria <> '{UNIT_TRANSFER}';
-- The events that hold, without the cadastral type dated the day of the collection.
CREATE VIEW painel_evento AS
SELECT c.id_sei_process_principal AS processo, e.id_sei_process AS processo_origem, e.tipo, e.data, e.atributo, e.valor_anterior, e.valor,
       e.id_sei_document, e.pagina, e.trecho, e.forca_da_prova, e.estado_da_regra
FROM caso_evento e JOIN caso c ON c.id_case = e.id_case
WHERE e.invalidado_por = '' AND e.base_da_data <> '{DATE_OF_COLLECTION}';
CREATE VIEW painel_etapa AS
SELECT c.id_sei_process_principal AS processo, s.ordem, s.etapa, s.orgao, s.descricao, s.alcancada_em, s.base, s.id_sei_document, s.unidade
FROM caso_etapa s JOIN caso c ON c.id_case = s.id_case;
"""
