"""The life of a case as the dashboard draws it: the movements of each process, the dated events of the case, and its stages.

- ``processo_andamento``: every movement the portal lists, in its order. The category is the collector's word (English, durable data);
- ``caso_evento``: every dated event the builder read, with the document, page and excerpt that prove it, and the registration of the
  principal process (``autuacao``, from the portal's header). Invalidated events stay, with who invalidated them;
- ``etapa_modelo`` and ``etapa_prova``: the stages of each class, from ``etapas_por_classe.csv``, and what proves each one;
- ``caso_etapa``: each stage of a case, dated by its first proof. An event proves it (``direto``); a document of the stage's kind only
  suggests it (``indicio``). A stage nothing proves has no date: it is not "pending" or "next" (P-24: no progress, no current stage);
- ``categoria_documento``: the category of each kind of document, from ``categoria_por_tipo_de_documento.csv``.
"""

from case_consolidation.evidence_vocabulary import DATE_OF_COLLECTION

TIMELINE_TABLES = ("processo_andamento", "caso_evento", "etapa_modelo", "etapa_prova", "categoria_documento")

TIMELINE_DDL = f"""
CREATE TABLE processo_andamento (
    id_sei_process TEXT NOT NULL,
    ordem INTEGER NOT NULL,           -- the portal's order
    ocorrido_em TEXT NOT NULL,        -- date and time, as the portal gives them
    unidade TEXT NOT NULL,
    unidade_nome TEXT NOT NULL,
    categoria TEXT NOT NULL,          -- the collector's word: document_registered, unit_transfer, process_annexed, ...
    descricao TEXT NOT NULL,          -- as the portal writes it (it may name the logins of the SEI users)
    protocolo_citado TEXT NOT NULL,   -- the document number the movement cites; empty when none
    id_sei_document TEXT NOT NULL,    -- that document in ficha_documento; empty when it was not collected
    PRIMARY KEY (id_sei_process, ordem)
);
CREATE TABLE caso_evento (
    id_case TEXT NOT NULL,
    id_sei_process TEXT NOT NULL,
    chave TEXT NOT NULL,              -- the event's key in the processing base ('autuacao' for the registration; 'evento:<id>' for one with no key)
    tipo TEXT NOT NULL,
    data TEXT NOT NULL,
    base_da_data TEXT NOT NULL,       -- documento, autuacao, or coleta (the day of the collection: not a moment of the case)
    atributo TEXT NOT NULL,           -- classe, rito, complexidade, resultado, acordo; empty for a plain milestone
    valor_anterior TEXT NOT NULL,
    valor TEXT NOT NULL,
    fonte TEXT NOT NULL,              -- what was read: titulo_do_documento, texto_do_documento, tipo_cadastral, cabecalho_do_caso, derivado
    id_sei_document TEXT NOT NULL,    -- empty for the registration and the cadastral type
    pagina INTEGER NOT NULL,
    trecho TEXT NOT NULL,
    forca_da_prova TEXT NOT NULL CHECK (forca_da_prova IN ('direto', 'indicio')),
    estado_da_regra TEXT NOT NULL CHECK (estado_da_regra IN ('observado', 'hipotese', 'suspenso')),
    invalidado_por TEXT NOT NULL,     -- the later fact that annuls it; empty while it holds
    PRIMARY KEY (id_sei_process, chave)
);
CREATE TABLE etapa_modelo (
    classe TEXT NOT NULL,
    ordem INTEGER NOT NULL,
    rito TEXT NOT NULL CHECK (rito IN ('', 'sumario', 'ordinario')),  -- empty: a stage of every rite of the class
    etapa TEXT NOT NULL,
    orgao TEXT NOT NULL,              -- the body the stage belongs to, in the words of the author roles
    descricao TEXT NOT NULL,
    PRIMARY KEY (classe, ordem)
);
CREATE TABLE etapa_prova (
    classe TEXT NOT NULL,
    ordem INTEGER NOT NULL,
    prova TEXT NOT NULL CHECK (prova IN ('evento', 'documento')),
    nome TEXT NOT NULL,               -- an event type, or a kind of document
    valor TEXT NOT NULL,              -- for an event: the value it must carry ("instauracao" of a "PA"); empty for any
    papel_do_autor TEXT NOT NULL,     -- for a document: who must have registered it; empty for anyone
    PRIMARY KEY (classe, ordem, prova, nome, valor)
);
CREATE TABLE categoria_documento (
    document_kind TEXT NOT NULL PRIMARY KEY,
    categoria TEXT NOT NULL
);
CREATE INDEX idx_caso_evento_case ON caso_evento (id_case, tipo);
-- Each stage of each case, dated by its first proof: an event before a document of the kind, then the earliest.
CREATE VIEW caso_etapa AS
WITH aplicaveis AS (
    SELECT c.id_case, m.classe, m.ordem, m.etapa, m.orgao, m.descricao
    FROM caso c JOIN etapa_modelo m ON m.classe = c.case_class AND (m.rito = '' OR m.rito = c.rito)
),
provas AS (
    SELECT a.id_case, a.ordem, e.data, 'direto' AS base, e.id_sei_process, e.id_sei_document, 1 AS preferencia
    FROM aplicaveis a
    JOIN etapa_prova p ON p.classe = a.classe AND p.ordem = a.ordem AND p.prova = 'evento'
    JOIN caso_evento e ON e.id_case = a.id_case AND e.tipo = p.nome AND (p.valor = '' OR e.valor = p.valor)
    WHERE e.invalidado_por = '' AND e.base_da_data <> '{DATE_OF_COLLECTION}' AND e.data <> ''
    UNION ALL
    SELECT a.id_case, a.ordem, f.document_date, 'indicio', f.id_sei_process, f.id_sei_document, 2
    FROM aplicaveis a
    JOIN etapa_prova p ON p.classe = a.classe AND p.ordem = a.ordem AND p.prova = 'documento'
    JOIN ficha_documento f ON f.id_case = a.id_case AND f.document_kind = p.nome AND (p.papel_do_autor = '' OR f.author_role = p.papel_do_autor)
    WHERE f.document_date <> ''
),
primeiras AS (
    SELECT id_case, ordem, data, base, id_sei_process, id_sei_document,
           ROW_NUMBER() OVER (PARTITION BY id_case, ordem ORDER BY preferencia, data, id_sei_document) AS posicao
    FROM provas
)
SELECT a.id_case, a.ordem, a.etapa, a.orgao, a.descricao, p.data AS alcancada_em, p.base, p.id_sei_process, p.id_sei_document,
       CASE WHEN f.approving_unit <> '' THEN f.approving_unit ELSE f.drafting_unit END AS unidade
FROM aplicaveis a
LEFT JOIN primeiras p ON p.id_case = a.id_case AND p.ordem = a.ordem AND p.posicao = 1
LEFT JOIN ficha_documento f ON f.id_sei_process = p.id_sei_process AND f.id_sei_document = p.id_sei_document;
"""
