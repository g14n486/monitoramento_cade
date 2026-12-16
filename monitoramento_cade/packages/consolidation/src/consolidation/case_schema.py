"""``caso``: one row per case, the aggregate of its processes and of the fichas of its documents.

What the dashboard shows of a case is computed here once, when the base is built (the outcome in force, the DEE, the last movement),
so that reading a case is a lookup and never a scan of the documents or the movements.
"""

CASE_DDL = """
CREATE TABLE caso (
    id_case TEXT NOT NULL PRIMARY KEY,
    grouping_rule TEXT NOT NULL,
    id_sei_process_principal TEXT NOT NULL,
    case_class TEXT NOT NULL,
    rito TEXT NOT NULL,
    complexidade TEXT NOT NULL,
    phase TEXT NOT NULL,           -- only the stage of an instauração line (PP, IA, PA); empty for a merger, which has none
    situacao TEXT NOT NULL CHECK (situacao IN ('', 'encerrado', 'em_tramitacao')),  -- empty: nothing proves either (absence of proof is not "open")
    situacao_basis TEXT NOT NULL,  -- the closing fact; 'fase_aberta'; 'encerramento' (the SG closed its instruction: the case is at the Tribunal); 'sem_prova'
    opened_on TEXT NOT NULL,
    closed_on TEXT NOT NULL,
    closing_basis TEXT NOT NULL,
    dias_ate_encerramento INTEGER, -- NULL while nothing closes the case
    resultado TEXT NOT NULL,       -- the outcome in force of the principal process (caso_resultado, ordem_desc = 1; P-21); empty when none was read
    data_decisao TEXT NOT NULL,
    dee INTEGER NOT NULL CHECK (dee IN (0, 1)),  -- a movement in the DEE or a document it registered (the movements are complete, so 0 is known)
    natureza_operacao TEXT NOT NULL,
    document_count INTEGER NOT NULL,
    ultimo_andamento_em TEXT NOT NULL,      -- the last movement of any of its processes: what an open case without proof of either still shows
    ultimo_andamento_unidade TEXT NOT NULL
);
"""
