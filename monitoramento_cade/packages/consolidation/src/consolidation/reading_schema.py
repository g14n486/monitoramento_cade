"""The readings by document in the consolidated base (plan, 3.3, 3.4 and 5.8): the calls, their long lists, the aggregation rules, and the
process ficha that SQL makes of them.

- ``leitura``: one row per call (or piece), with the measured use and whether it is the current method (``vigente``, from ``[leitura]``);
- ``afirmacao``, ``ato``, ``parte_citada``, ``representacao``, ``leitura_processo_citado``: what each document said, with the page and the segment,
  and its proof: ``prova`` (the words copied from the segment), ``contexto`` (what they show, in one sentence) and ``prova_conferida`` (1 when
  the words are in the segment, checked in code; 0 for a reading made before proofs were asked, which has no ``prova``);
  a person's correction (``dict/correcoes.csv``) is an ``afirmacao`` with ``metodo = 'humano'``, which wins over any reading;
- ``regra_agregacao`` and ``invariante``: data versioned in git (the CSV files beside this module);
- ``ficha_processo``, ``ficha_lista``, ``ficha_vinculo``, ``ficha_observacao``: the ficha of each process, filled from the views of reading_views.

Plain SQL, like the rest of the consolidated base; nothing here is a processing table.
"""

def proved(alias: str, schema: str = "") -> str:
    """The SQL condition for a reading's item to count: its segment is in the pack and, when the reading was asked for proofs, the proof is in
    that segment. A person's correction (no reading) and a reading made before proofs were asked count by their segment alone."""
    return (f"{alias}.verificado = 1 AND ({alias}.prova_conferida = 1 OR NOT EXISTS (SELECT 1 FROM {schema}leitura p"
            f" WHERE p.id_leitura = {alias}.id_leitura AND p.pede_prova = 1))")


READING_TABLES = ("leitura", "afirmacao", "ato", "parte_citada", "representacao", "leitura_processo_citado", "regra_agregacao", "invariante",
                  "ficha_processo", "ficha_lista", "ficha_vinculo", "ficha_observacao")

READING_TABLES_DDL = """
CREATE TABLE leitura (
    id_leitura TEXT NOT NULL PRIMARY KEY,
    id_case TEXT NOT NULL,
    id_sei_process TEXT NOT NULL,
    id_sei_document TEXT NOT NULL,
    document_date TEXT NOT NULL,
    document_kind TEXT NOT NULL,
    familia TEXT NOT NULL,          -- ac, condutas, apac_consulta, geral (art. 48 of Lei 12.529/2011)
    orgao TEXT NOT NULL,            -- the issuing body: sg, tribunal, procade, dee, parte, outro
    nivel TEXT NOT NULL,            -- completo, partes, atos, curto
    pedaco INTEGER NOT NULL,
    pedacos INTEGER NOT NULL,
    prompt_version TEXT NOT NULL,
    schema_version TEXT NOT NULL,
    modelo_pedido TEXT NOT NULL,
    modelo_usado TEXT NOT NULL,     -- what the CLI says answered; may differ from the one asked
    esforco TEXT NOT NULL,
    id_execucao TEXT NOT NULL,
    tokens_entrada INTEGER NOT NULL,
    tokens_cache_criado_5m INTEGER NOT NULL,
    tokens_cache_criado_1h INTEGER NOT NULL,
    tokens_cache_lido INTEGER NOT NULL,
    tokens_saida INTEGER NOT NULL,
    tokens_raciocinio INTEGER NOT NULL,  -- inside the output
    caracteres_texto_documento INTEGER NOT NULL,
    custo_usd REAL NOT NULL,        -- the API-price equivalent the CLI reports, not a charge
    base_custo TEXT NOT NULL,
    duracao_ms INTEGER NOT NULL,
    duracao_api_ms INTEGER NOT NULL,
    ttft_ms INTEGER NOT NULL,
    turnos INTEGER NOT NULL,
    stop_reason TEXT NOT NULL,
    categoria TEXT NOT NULL,
    descricao TEXT NOT NULL,
    motivo TEXT NOT NULL,
    esquema_ok INTEGER NOT NULL CHECK (esquema_ok IN (0, 1)),
    trechos_validos INTEGER NOT NULL,
    trechos_pedidos INTEGER NOT NULL,
    erros_conferencia TEXT NOT NULL,
    executado_em TEXT NOT NULL,
    pasta TEXT NOT NULL,            -- the folder with entrada.md, resposta.json, meta.json and cli.json
    vigente INTEGER NOT NULL CHECK (vigente IN (0, 1)),  -- 1: the reading of this document under the method [leitura] chooses
    categoria_prova TEXT NOT NULL,  -- the words of the document that prove its category (descricao is a summary and proves nothing)
    categoria_prova_conferida INTEGER NOT NULL CHECK (categoria_prova_conferida IN (0, 1)),
    pede_prova INTEGER NOT NULL CHECK (pede_prova IN (0, 1))  -- 1: its schema asked every item for a proof (revision 2 on); 0: read before that
);

CREATE TABLE afirmacao (
    id_case TEXT NOT NULL,
    id_sei_process TEXT NOT NULL,
    id_sei_document TEXT NOT NULL,  -- empty for a person's correction
    document_date TEXT NOT NULL,
    familia TEXT NOT NULL,
    orgao TEXT NOT NULL,
    campo TEXT NOT NULL,
    valor TEXT NOT NULL,
    pagina INTEGER NOT NULL,
    trecho TEXT NOT NULL,
    verificado INTEGER NOT NULL CHECK (verificado IN (0, 1)),  -- the segment the answer points at exists in the pack
    metodo TEXT NOT NULL CHECK (metodo IN ('llm', 'humano', 'importado')),
    id_leitura TEXT NOT NULL,       -- empty for a person's correction (its author is in trecho)
    prova TEXT NOT NULL,
    contexto TEXT NOT NULL,
    prova_conferida INTEGER NOT NULL CHECK (prova_conferida IN (0, 1))
);

CREATE TABLE ato (
    id_case TEXT NOT NULL,
    id_sei_process TEXT NOT NULL,
    id_sei_document TEXT NOT NULL,
    data TEXT NOT NULL,             -- as the text writes it; empty when it gives none (then the document date orders it)
    ato TEXT NOT NULL,
    orgao TEXT NOT NULL,            -- who performed the act, as the text says
    orgao_emissor TEXT NOT NULL,    -- who issued the document that records it
    pagina INTEGER NOT NULL,
    trecho TEXT NOT NULL,
    verificado INTEGER NOT NULL CHECK (verificado IN (0, 1)),
    id_leitura TEXT NOT NULL,
    prova TEXT NOT NULL,
    contexto TEXT NOT NULL,
    prova_conferida INTEGER NOT NULL CHECK (prova_conferida IN (0, 1))
);

CREATE TABLE parte_citada (
    id_case TEXT NOT NULL,
    id_sei_process TEXT NOT NULL,
    id_sei_document TEXT NOT NULL,
    nome TEXT NOT NULL,
    nome_key TEXT NOT NULL,
    papel TEXT NOT NULL,
    cnpj_root TEXT NOT NULL,
    habilitacao TEXT NOT NULL,
    pagina INTEGER NOT NULL,
    verificado INTEGER NOT NULL CHECK (verificado IN (0, 1)),
    id_leitura TEXT NOT NULL,
    trecho TEXT NOT NULL,
    prova TEXT NOT NULL,
    contexto TEXT NOT NULL,
    prova_conferida INTEGER NOT NULL CHECK (prova_conferida IN (0, 1))
);

CREATE TABLE representacao (       -- one row per entity: a reading item naming a firm and a consultancy is two rows (a firm is a row, never a column)
    id_case TEXT NOT NULL,
    id_sei_process TEXT NOT NULL,
    id_sei_document TEXT NOT NULL,
    parte TEXT NOT NULL,
    parte_key TEXT NOT NULL,
    entidade TEXT NOT NULL,         -- as written; the dictionary name when the key matches one (origem = 'dicionario'); empty when only a person is named
    entidade_key TEXT NOT NULL,
    entidade_tipo TEXT NOT NULL CHECK (entidade_tipo IN ('escritorio_de_direito', 'consultoria_economica')),
    pessoa TEXT NOT NULL,           -- the lawyer or the consultant
    oab TEXT NOT NULL,
    origem TEXT NOT NULL CHECK (origem IN ('documento', 'dicionario')),
    pagina INTEGER NOT NULL,
    verificado INTEGER NOT NULL CHECK (verificado IN (0, 1)),
    id_leitura TEXT NOT NULL,
    trecho TEXT NOT NULL,
    prova TEXT NOT NULL,
    contexto TEXT NOT NULL,
    prova_conferida INTEGER NOT NULL CHECK (prova_conferida IN (0, 1))
);

CREATE TABLE leitura_processo_citado (
    id_sei_process TEXT NOT NULL,
    id_sei_document TEXT NOT NULL,
    numero TEXT NOT NULL,
    relacao TEXT NOT NULL,
    verificado INTEGER NOT NULL CHECK (verificado IN (0, 1)),
    id_leitura TEXT NOT NULL,
    pagina INTEGER NOT NULL,
    trecho TEXT NOT NULL,
    prova TEXT NOT NULL,
    contexto TEXT NOT NULL,
    prova_conferida INTEGER NOT NULL CHECK (prova_conferida IN (0, 1))
);

CREATE TABLE regra_agregacao (
    campo TEXT NOT NULL PRIMARY KEY,
    regra TEXT NOT NULL CHECK (regra IN ('primeira', 'ultima', 'decisoria', 'qualquer_ato', 'uniao')),
    ato_exigido TEXT NOT NULL,      -- for qualquer_ato: the act without which "sim" is not taken
    observacao TEXT NOT NULL
);

CREATE TABLE invariante (
    id_regra TEXT NOT NULL PRIMARY KEY,
    tipo TEXT NOT NULL CHECK (tipo IN ('rejeicao', 'lacuna', 'alerta')),  -- rejeicao: the value is dropped; lacuna: a piece is missing; alerta: look at it
    artigo TEXT NOT NULL,
    descricao TEXT NOT NULL
);

CREATE TABLE ficha_processo (
    id_sei_process TEXT NOT NULL PRIMARY KEY,
    id_case TEXT NOT NULL,
    case_class TEXT NOT NULL,
    objeto TEXT NOT NULL, natureza_operacao TEXT NOT NULL, setor TEXT NOT NULL, origem_processo TEXT NOT NULL, rito TEXT NOT NULL,
    rito_convertido TEXT NOT NULL, declarado_complexo TEXT NOT NULL, fase_atual TEXT NOT NULL, situacao TEXT NOT NULL, decisao_resultado TEXT NOT NULL,
    recomendacao_sg TEXT NOT NULL, medida_preventiva TEXT NOT NULL,
    documentos_lidos INTEGER NOT NULL,
    leituras INTEGER NOT NULL,
    custo_usd REAL NOT NULL,
    conflitos INTEGER NOT NULL,
    sintese TEXT NOT NULL,          -- empty: the short call over the consolidated facts (plan, 3.5) is not built yet
    resumo_busca TEXT NOT NULL,
    arquivo_md TEXT NOT NULL        -- the ficha.md written by ``consolidation fichas``; empty until then
);

CREATE TABLE ficha_lista (
    id_sei_process TEXT NOT NULL,
    lista TEXT NOT NULL,            -- a party role (requerente, representada, ...), escritorio_de_direito, consultoria_economica, pessoa, conduta
    nome TEXT NOT NULL,
    nome_key TEXT NOT NULL,
    PRIMARY KEY (id_sei_process, lista, nome_key)
);

CREATE TABLE ficha_vinculo (
    id_sei_process TEXT NOT NULL,
    parte TEXT NOT NULL, papel TEXT NOT NULL, habilitacao TEXT NOT NULL, entidade TEXT NOT NULL, entidade_tipo TEXT NOT NULL, pessoa TEXT NOT NULL,
    oab TEXT NOT NULL,
    id_sei_document TEXT NOT NULL,
    origem TEXT NOT NULL CHECK (origem IN ('documento', 'dicionario'))
);

CREATE TABLE ficha_observacao (
    id_sei_process TEXT NOT NULL,
    tipo TEXT NOT NULL,             -- conflito, or the id of a legal invariant
    texto TEXT NOT NULL,
    id_sei_document TEXT NOT NULL
);

CREATE INDEX idx_afirmacao_case ON afirmacao (id_case, campo);
CREATE INDEX idx_ato_case ON ato (id_case, ato);
CREATE INDEX idx_leitura_document ON leitura (id_sei_process, id_sei_document);
CREATE INDEX idx_ficha_lista_name ON ficha_lista (lista, nome_key);
CREATE INDEX idx_ficha_vinculo_entity ON ficha_vinculo (entidade_tipo, entidade);
"""
