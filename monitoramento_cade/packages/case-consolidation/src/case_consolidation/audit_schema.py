"""The consolidated tables of checking and auditing: every reading of an extracted item, the state it gives the item, and the flags.

Kept apart from the descriptive tables (case, process, document) because they answer another question: not what
the case says, but how sure we are of it and where to look first.
"""

AUDIT_TABLES = ("conferencia", "alerta_tipo", "alerta_auditoria")

AUDIT_DDL = """
-- Every reading of an extracted item, by the method that read it: the automatic reading of the context ('apoia' or 'alerta'),
-- a model ('confirma', 'contesta', 'incerto') and the person who confirmed a model's verdict. Nothing here changes a value.
CREATE TABLE conferencia (
    id_case TEXT NOT NULL,
    id_sei_process TEXT NOT NULL,
    id_sei_document TEXT NOT NULL,  -- empty when the item is no longer extracted (an old verdict)
    item_tipo TEXT NOT NULL CHECK (item_tipo IN ('evento', 'observacao')),
    item_chave TEXT NOT NULL,
    pagina INTEGER NOT NULL,
    metodo TEXT NOT NULL CHECK (metodo IN ('contexto', 'modelo', 'pessoa')),
    resultado TEXT NOT NULL CHECK (resultado IN ('apoia', 'alerta', 'confirma', 'contesta', 'incerto')),
    conferido_por TEXT NOT NULL,    -- the check, the exact model, or the reviewer
    detalhe TEXT NOT NULL,
    trecho TEXT NOT NULL,           -- the passage the rule read (contexto) or the quote of the verdict (modelo, pessoa)
    id_execucao TEXT NOT NULL,
    atual INTEGER NOT NULL CHECK (atual IN (0, 1))  -- 0: a verdict on an older version of the document, kept for the record
);

-- The reading that decides an item's state: a person over a model over the automatic reading; within one method, the more severe.
CREATE VIEW item_conferencia AS
SELECT id_case, id_sei_process, id_sei_document, pagina, item_chave, conferencia, conferida_por, detalhe FROM (
    SELECT id_case, id_sei_process, id_sei_document, pagina, item_chave, detalhe,
           CASE resultado WHEN 'confirma' THEN 'confirmada' WHEN 'contesta' THEN 'contestada' WHEN 'incerto' THEN 'incerta'
                          WHEN 'alerta' THEN 'com_alerta' ELSE 'sem_alerta' END AS conferencia,
           CASE metodo WHEN 'contexto' THEN 'contexto' ELSE metodo || ':' || conferido_por END AS conferida_por,
           ROW_NUMBER() OVER (PARTITION BY id_sei_process, item_chave
                              ORDER BY CASE metodo WHEN 'pessoa' THEN 3 WHEN 'modelo' THEN 2 ELSE 1 END DESC,
                                       CASE resultado WHEN 'contesta' THEN 3 WHEN 'alerta' THEN 3 WHEN 'incerto' THEN 2 WHEN 'confirma' THEN 1 ELSE 0 END DESC,
                                       conferido_por) AS ordem
    FROM conferencia WHERE atual = 1)
WHERE ordem = 1;

-- What an auditing agent starts from: one row per possible problem, with the code that says what to check (alerta_tipo).
CREATE TABLE alerta_tipo (
    codigo TEXT NOT NULL PRIMARY KEY,
    severidade TEXT NOT NULL CHECK (severidade IN ('alta', 'media', 'baixa')),
    etapa TEXT NOT NULL,            -- where the problem would be: coleta, texto, processamento, conferencia, ia
    descricao TEXT NOT NULL,
    o_que_conferir TEXT NOT NULL
);
CREATE TABLE alerta_auditoria (
    codigo TEXT NOT NULL REFERENCES alerta_tipo (codigo),
    severidade TEXT NOT NULL,
    id_case TEXT NOT NULL,
    id_sei_process TEXT NOT NULL,
    id_sei_document TEXT NOT NULL,  -- empty for a flag about the whole case
    page INTEGER NOT NULL,
    item_chave TEXT NOT NULL,       -- the evidence's item_chave, the proposal's pack_id, or empty for a document or a case
    detalhe TEXT NOT NULL,
    url TEXT NOT NULL               -- the document (or process) on the SEI portal, to open it
);

CREATE INDEX idx_conferencia_item ON conferencia (id_sei_process, item_chave);
CREATE INDEX idx_alerta_codigo ON alerta_auditoria (codigo, severidade);
CREATE INDEX idx_alerta_case ON alerta_auditoria (id_case);
"""
