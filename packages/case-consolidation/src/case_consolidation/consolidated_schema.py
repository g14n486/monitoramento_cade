"""The consolidated base: what the dashboard and the models read. Plain SQL only (no SQLite-only features), so each table can move to a Postgres schema as it is.

Three levels, caso -> processo -> documento, and two tables of provenance:
- ``ficha_documento`` (one row per document, all collected documents) and the processes it cites;
- ``caso`` and ``processo``: the case ficha is the aggregate of the fichas of its documents; the sector (CNAE) and the parties sit on the process;
- ``caso_rito_historico`` and ``caso_rito_trajetoria``: the rite each document asserts, in order, and whether the case kept or changed it;
- ``processo_relacao``: links between processes, from the portal and from citations in the text, never interpreted beyond what the source says;
- ``participacao`` and ``caso_participacao``: who (a law firm, a lawyer, an economic consultancy) acts for whom, or was only mentioned. A firm is a row, never a column;
- ``evidencia`` (the page and the quote that prove each value) and ``execucao`` (what produced it: rules at a commit, or a model at a version).

Nothing here is a processing table: it is dropped and rebuilt whole by every run, so it needs no migrations.
"""

from case_consolidation.audit_schema import AUDIT_DDL, AUDIT_TABLES

CONSOLIDATED_TABLES = ("caso", "caso_participacao", "processo", "processo_cnae", "processo_relacao", "parte", "ficha_documento", "ficha_documento_processo_citado",
                       "participacao", "evidencia", "execucao", "proposta_ia", *AUDIT_TABLES)

_CORE_DDL = """
CREATE TABLE execucao (
    id_execucao TEXT NOT NULL PRIMARY KEY,
    metodo TEXT NOT NULL CHECK (metodo IN ('regra', 'llm', 'indefinido')),  -- indefinido: an answer from before the model id was recorded
    git_commit TEXT NOT NULL,
    code_modified INTEGER NOT NULL CHECK (code_modified IN (0, 1)),
    logic_hash TEXT NOT NULL,
    dictionaries_hash TEXT NOT NULL,
    model_id TEXT NOT NULL,
    model_label TEXT NOT NULL,
    effort TEXT NOT NULL,
    runner_version TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    executed_at TEXT NOT NULL
);

CREATE TABLE processo (
    id_sei_process TEXT NOT NULL PRIMARY KEY,
    id_case TEXT NOT NULL,
    is_principal INTEGER NOT NULL CHECK (is_principal IN (0, 1)),
    case_class TEXT NOT NULL,
    registered_type TEXT NOT NULL,
    opened_on TEXT NOT NULL,
    closed_on TEXT NOT NULL,
    natureza_operacao TEXT NOT NULL,  -- of a merger, as the edital or the notification states it ("aquisição de controle"); empty when not read
    url TEXT NOT NULL                 -- the process page on the SEI portal, as collected (not checked to still open without the access challenge)
);

CREATE TABLE parte (
    id_sei_process TEXT NOT NULL,
    party_name TEXT NOT NULL,      -- as written in the process
    party_key TEXT NOT NULL,       -- the same company under its spellings ("TIM S A" and "Tim S.A." -> "tim"); filter across processes by this
    origin TEXT NOT NULL,          -- interessado (listed by the SEI) or outorgante (granted a power of attorney in it)
    role TEXT NOT NULL,            -- requerente, representada, denunciante, ...; empty when no caption says it
    cnpj_root TEXT NOT NULL,       -- the first 8 digits of its CNPJ when the text ties one to it; empty otherwise
    PRIMARY KEY (id_sei_process, party_name)
);

CREATE TABLE processo_relacao (
    id_sei_process TEXT NOT NULL,
    related_process TEXT NOT NULL,
    relation_type TEXT NOT NULL,   -- the source's own word: restricted_appendix, document_moved, linked (portal); citado, relacionado (text)
    fonte TEXT NOT NULL CHECK (fonte IN ('portal', 'texto')),
    id_sei_document TEXT NOT NULL, -- the citing document; empty for a link listed by the portal
    page INTEGER NOT NULL,
    related_in_base INTEGER NOT NULL CHECK (related_in_base IN (0, 1)),  -- 0: the related process was not collected, so nothing more is known of it
    url TEXT NOT NULL,
    PRIMARY KEY (id_sei_process, related_process, relation_type, fonte, id_sei_document)
);

CREATE TABLE caso (
    id_case TEXT NOT NULL PRIMARY KEY,
    grouping_rule TEXT NOT NULL,
    id_sei_process_principal TEXT NOT NULL,
    case_class TEXT NOT NULL,
    rito TEXT NOT NULL,
    complexidade TEXT NOT NULL,
    phase TEXT NOT NULL,           -- only the stage of an instauração line (PP, IA, PA); empty for a merger, which has none
    situacao TEXT NOT NULL CHECK (situacao IN ('', 'encerrado', 'em_tramitacao')),  -- empty: nothing proves either (absence of proof is not "open")
    situacao_basis TEXT NOT NULL,  -- the closing fact, 'fase_aberta', or 'sem_prova'
    opened_on TEXT NOT NULL,
    closed_on TEXT NOT NULL,
    closing_basis TEXT NOT NULL,
    natureza_operacao TEXT NOT NULL,
    document_count INTEGER NOT NULL
);

CREATE TABLE ficha_documento (
    id_case TEXT NOT NULL,
    id_sei_process TEXT NOT NULL,
    id_sei_document TEXT NOT NULL,
    document_type TEXT NOT NULL,   -- the title as the SEI shows it ("Nota Técnica 14")
    document_kind TEXT NOT NULL,   -- the builder's vocabulary ("nota_tecnica")
    document_date TEXT NOT NULL,
    author_role TEXT NOT NULL,     -- from the unit that registered the document in the SEI
    signatures INTEGER NOT NULL,   -- signatures recorded in the movements; 0 for a filing or an unsigned piece
    drafting_unit TEXT NOT NULL,   -- unit of the first signature: who wrote it ("CGAA4"); empty without signature
    drafting_role TEXT NOT NULL,
    approving_unit TEXT NOT NULL,  -- unit of the last signature: whose position it states ("SG" on a Nota Técnica signed by the Superintendent)
    approving_role TEXT NOT NULL,
    text_status TEXT NOT NULL,     -- whether the text was read; a document without text is invisible to any search over it
    text_extractor TEXT NOT NULL,  -- the program, version and options that read it: what a search or an embedding of this text must name
    pages INTEGER NOT NULL,
    file_sha256 TEXT NOT NULL,
    rito TEXT NOT NULL,            -- only what this very document asserts
    rito_basis TEXT NOT NULL CHECK (rito_basis IN ('', 'convertido', 'adotado', 'pedido')),
    rito_de TEXT NOT NULL,         -- the rite a conversion started from ("sumario" -> rito "ordinario"); empty otherwise
    complexidade TEXT NOT NULL,
    resultado TEXT NOT NULL,       -- the outcome this document decides, read from its dispositive part ("aprovado_sem_restricoes"); empty otherwise
    decisor TEXT NOT NULL CHECK (decisor IN ('', 'sg', 'plenario')),
    mercado_relevante INTEGER NOT NULL CHECK (mercado_relevante IN (0, 1)),  -- the topic is discussed here (pages in evidencia); not which market was adopted
    url TEXT NOT NULL,             -- the document on the SEI portal, as collected; empty when the portal gave none
    PRIMARY KEY (id_sei_process, id_sei_document)
);

-- The rite each document asserts, with the one asserted before it in the same case; the rite registered at collection is not here,
-- because its date is the day of the collection, not a moment in the life of the case.
CREATE VIEW caso_rito_historico AS
SELECT id_case, id_sei_process, id_sei_document, document_type, document_date, rito, rito_basis, rito_de,
       LAG(rito) OVER (PARTITION BY id_case ORDER BY document_date, id_sei_document) AS rito_anterior
FROM ficha_documento
WHERE rito <> '';

-- What the documents say about the rite of a case: the first rite asked for; the rite it started with (the first one adopted, or the one a
-- conversion started from); the latest; the conversions. trajetoria:
--   mudou                        a document converts the rite, or two documents adopt different rites;
--   adotado_diferente_do_pedido  the parties asked for one rite and the first decision adopted the other (no conversion act);
--   manteve                      one rite throughout, as asked when a request is on record;
--   sem_prova                    no document adopts or converts a rite (a request alone is not the rite of the case).
CREATE VIEW caso_rito_trajetoria AS
WITH resumo AS (
    SELECT c.id_case,
           (SELECT h.rito FROM caso_rito_historico h WHERE h.id_case = c.id_case AND h.rito_basis = 'pedido'
            ORDER BY h.document_date, h.id_sei_document LIMIT 1) AS rito_pedido,
           (SELECT CASE WHEN h.rito_basis = 'convertido' AND h.rito_de <> '' THEN h.rito_de ELSE h.rito END FROM caso_rito_historico h
            WHERE h.id_case = c.id_case AND h.rito_basis <> 'pedido' ORDER BY h.document_date, h.id_sei_document LIMIT 1) AS rito_inicial,
           (SELECT h.rito FROM caso_rito_historico h WHERE h.id_case = c.id_case AND h.rito_basis <> 'pedido'
            ORDER BY h.document_date DESC, h.id_sei_document DESC LIMIT 1) AS rito_atual,
           (SELECT COUNT(*) FROM caso_rito_historico h WHERE h.id_case = c.id_case AND h.rito_basis = 'convertido') AS conversoes,
           (SELECT COUNT(DISTINCT h.rito) FROM caso_rito_historico h WHERE h.id_case = c.id_case AND h.rito_basis <> 'pedido') AS ritos_adotados
    FROM caso c
)
SELECT id_case, rito_pedido, rito_inicial, rito_atual, conversoes,
       CASE WHEN rito_inicial IS NULL THEN 'sem_prova'
            WHEN conversoes > 0 OR ritos_adotados > 1 THEN 'mudou'
            WHEN rito_pedido IS NOT NULL AND rito_pedido <> rito_inicial THEN 'adotado_diferente_do_pedido'
            ELSE 'manteve' END AS trajetoria
FROM resumo;

-- Every decision of a case, read from the dispositive part of the SG's despacho or of the Plenary's certidão de julgamento,
-- with merito = 0 for a ruling on motions for clarification (embargos), which does not replace the merits. Among the merits,
-- newest first: ordem_desc = 1 is the outcome as it stands (an SG's impugnação is followed by the Plenary's decision).
-- A title never gives an outcome, and a session with a request to review decides nothing. Per-party outcomes (who was
-- convicted) are in the excerpt, not in a column.
CREATE VIEW caso_resultado AS
WITH decisoes AS (SELECT id_case, id_sei_process, id_sei_document, document_type, document_date, decisor, resultado,
                         CASE WHEN resultado = 'embargos_julgados' THEN 0 ELSE 1 END AS merito
                  FROM ficha_documento WHERE resultado <> '')
SELECT id_case, id_sei_process, id_sei_document, document_type, document_date, decisor, resultado, merito,
       CASE WHEN merito = 1 THEN ROW_NUMBER() OVER (PARTITION BY id_case, merito ORDER BY document_date DESC, id_sei_document DESC) END AS ordem_desc
FROM decisoes;

CREATE TABLE processo_cnae (
    id_sei_process TEXT NOT NULL,
    cnae TEXT NOT NULL,
    origem TEXT NOT NULL CHECK (origem IN ('declarado_no_edital', 'dono_provado')),  -- a CNAE nobody owns is not a sector of the case
    subject_party TEXT NOT NULL,   -- the company that owns it (a party_name of parte); empty when declared in the edital
    documents INTEGER NOT NULL,    -- in how many documents it was read (the pages are in evidencia)
    cnae_divisao TEXT NOT NULL,    -- the first two digits: filter "same sector" at this level or by section, not only by the exact code
    cnae_secao TEXT NOT NULL,
    cnae_secao_nome TEXT NOT NULL,
    PRIMARY KEY (id_sei_process, cnae, origem, subject_party)
);

CREATE VIEW caso_cnae AS
SELECT DISTINCT p.id_case, c.cnae, c.origem, c.subject_party
FROM processo p JOIN processo_cnae c ON c.id_sei_process = p.id_sei_process;

CREATE TABLE participacao (
    id_sei_process TEXT NOT NULL,
    id_sei_document TEXT NOT NULL,
    entity_name TEXT NOT NULL,       -- empty when only a lawyer is known (a power of attorney of a firm in no dictionary)
    entity_kind TEXT NOT NULL,       -- escritorio_de_direito, consultoria_economica; empty with the entity
    person_name TEXT NOT NULL,       -- the lawyer or the person named; empty when only the firm is
    person_oab TEXT NOT NULL,        -- "SP-123456" when the instrument gives it
    relation TEXT NOT NULL,          -- representacao (acts for the party), assessoria_economica (opinion for the party), mencao (only named)
    role TEXT NOT NULL,
    party_name TEXT NOT NULL,        -- the party it acts for or is linked to; empty when the text names none or several (see candidatas)
    candidatas TEXT NOT NULL,        -- a mention near several parties that proves none: "Parte A | Parte B"; empty otherwise
    applies_to_case INTEGER NOT NULL CHECK (applies_to_case IN (0, 1)),  -- 0: the document refers to another process
    evidence_strength TEXT NOT NULL,
    referenced_process TEXT NOT NULL,
    page INTEGER NOT NULL,
    trecho TEXT NOT NULL,
    id_execucao TEXT NOT NULL
);

CREATE TABLE caso_participacao (
    id_case TEXT NOT NULL,
    entity_name TEXT NOT NULL,
    entity_kind TEXT NOT NULL,
    person_name TEXT NOT NULL,
    person_oab TEXT NOT NULL,
    relation TEXT NOT NULL,
    party_name TEXT NOT NULL,
    documents INTEGER NOT NULL,
    first_document_date TEXT NOT NULL,
    last_document_date TEXT NOT NULL,
    PRIMARY KEY (id_case, entity_name, person_name, relation, party_name)
);

CREATE TABLE ficha_documento_processo_citado (
    id_sei_process TEXT NOT NULL,
    id_sei_document TEXT NOT NULL,
    cited_process TEXT NOT NULL,
    mentions INTEGER NOT NULL,
    footnote_mentions INTEGER NOT NULL,
    PRIMARY KEY (id_sei_process, id_sei_document, cited_process)
);

CREATE TABLE evidencia (
    id_sei_process TEXT NOT NULL,
    id_sei_document TEXT NOT NULL,
    campo TEXT NOT NULL,
    valor TEXT NOT NULL,
    pagina INTEGER NOT NULL,
    trecho TEXT NOT NULL,
    origem TEXT NOT NULL,  -- what proved it: the event type, 'observacao:<kind>', 'participacao:<relation>', ...
    id_execucao TEXT NOT NULL,
    item_chave TEXT NOT NULL,      -- the event's or observation's key in the processing base (empty for counts and citations): its rows in conferencia
    conferencia TEXT NOT NULL CHECK (conferencia IN ('nao_conferida', 'sem_alerta', 'com_alerta', 'confirmada', 'contestada', 'incerta')),
    conferida_por TEXT NOT NULL    -- 'contexto' (the automatic reading), 'modelo:<id>' or 'pessoa:<name>'; empty when nao_conferida
);

CREATE TABLE proposta_ia (
    id_case TEXT NOT NULL,
    id_sei_process TEXT NOT NULL,
    id_sei_document TEXT NOT NULL,  -- empty for a citation dossier, which has no single document
    variavel TEXT NOT NULL,
    source_ref TEXT NOT NULL,
    pack_id TEXT NOT NULL,
    status TEXT NOT NULL,
    answer_json TEXT NOT NULL,
    quote TEXT NOT NULL,
    quote_page INTEGER NOT NULL,
    reason TEXT NOT NULL,
    id_execucao TEXT NOT NULL,
    promoted_by TEXT NOT NULL,
    promoted_at TEXT NOT NULL,
    desatualizada INTEGER NOT NULL CHECK (desatualizada IN (0, 1)),  -- made on an older version of the document (or, for a dossier, of the builder's logic)
    PRIMARY KEY (id_sei_process, variavel, source_ref, pack_id, id_execucao)  -- two models answering one pack are two rows, to compare
);

CREATE INDEX idx_ficha_documento_case ON ficha_documento (id_case);
CREATE INDEX idx_evidencia_item ON evidencia (id_sei_process, item_chave);
CREATE INDEX idx_evidencia_document ON evidencia (id_sei_process, id_sei_document, campo);
CREATE INDEX idx_participacao_entity ON participacao (entity_name, relation);
CREATE INDEX idx_participacao_person ON participacao (person_name, relation);
CREATE INDEX idx_parte_key ON parte (party_key);
CREATE INDEX idx_processo_cnae_division ON processo_cnae (cnae_divisao);
"""

CONSOLIDATED_DDL = _CORE_DDL + AUDIT_DDL
