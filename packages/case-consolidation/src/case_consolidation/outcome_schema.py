"""The outcome of a case: a view over ``ficha_documento``, created after it."""

OUTCOME_DDL = """
-- Every decision of a case, read from the dispositive part of the SG's despacho or of the Plenary's certidão de julgamento,
-- per process (P-21: linked processes do not share outcomes, even when grouped into one case),
-- with merito = 0 for a ruling on motions for clarification (embargos), which does not replace the merits. Among the merits,
-- newest first: ordem_desc = 1 is the outcome as it stands (an SG's impugnação is followed by the Plenary's decision).
-- A title never gives an outcome, and a session with a request to review decides nothing. Per-party outcomes (who was
-- convicted) are in the excerpt, not in a column.
CREATE VIEW caso_resultado AS
WITH decisoes AS (SELECT id_case, id_sei_process, id_sei_document, document_type, document_date, decisor, resultado,
                         CASE WHEN resultado = 'embargos_julgados' THEN 0 ELSE 1 END AS merito
                  FROM ficha_documento WHERE resultado <> '')
SELECT id_case, id_sei_process, id_sei_document, document_type, document_date, decisor, resultado, merito,
       CASE WHEN merito = 1 THEN ROW_NUMBER() OVER (PARTITION BY id_sei_process, merito ORDER BY document_date DESC, id_sei_document DESC) END AS ordem_desc
FROM decisoes;
"""
