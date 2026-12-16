"""Reading in two stages by the legal anchor acts (plan, 5.7.2): the pieces the law makes mandatory or recapitulative are read first, and what
they prove narrows the reading of the rest of the file.

Stage ``ancoras``: the anchor kinds of the family (AC: notification form, edital, SG opinion and order, powers of attorney, certificate of
finality; conducts: opening order and technical note, the SG report of art. 74, the ProCADE opinion, vote, judgment and its certificate).
Stage ``restante``: the other documents, with the scope the anchors allow, read from the readings already imported:
- an AC approved without restrictions by the SG, with the certificate of finality and no appeal, call-up or distribution, needs no field
  of the Tribunal phase (arts. 54, I; 57, I; 65);
- a process opened by a body of art. 66, § 6 has no preparatory procedure to look for.
Nothing here presumes an outcome from a deadline (5.7.5): the scope only narrows what is asked, from acts read in documents.
"""

import sqlite3

from case_timeline_ai_filler.leitura.vocabulario import AC, CONDUTAS

ANCHORS, REST, ALL = "ancoras", "restante", "todas"
STAGES = (ANCHORS, REST, ALL)
ANCHOR_KINDS = {
    AC: ("formulario_notificacao", "edital", "parecer", "despacho_decisorio", "despacho_sg", "procuracao", "certidao_transito_julgado"),
    CONDUTAS: ("despacho_instauracao", "nota_tecnica", "relatorio", "parecer", "voto", "acordao", "certidao_julgamento", "representacao", "denuncia"),
}
_ACTS_OF_CASE = """
SELECT DISTINCT a.ato FROM case_ai_reading_acts a JOIN case_ai_readings r USING (id_leitura) WHERE r.case_id = ? AND a.verificado = 1
"""
_ORIGIN_OF_CASE = """
SELECT 1 FROM case_ai_reading_assertions s JOIN case_ai_readings r USING (id_leitura)
WHERE r.case_id = ? AND s.campo = 'origem_processo' AND s.valor = 'legitimado_art_66_6' AND s.verificado = 1 LIMIT 1
"""
_OPENS_TRIBUNAL_PHASE = {"recurso_de_terceiro", "avocacao", "distribuicao_relator", "impugnacao_sg", "julgamento_tribunal"}


def is_anchor(family: str, document_kind: str) -> bool:
    return document_kind in ANCHOR_KINDS.get(family, ())


def in_stage(stage: str, family: str, document_kind: str) -> bool:
    """A family without anchors (APAC, consultation, unknown class) is read whole in the first stage."""
    if stage == ALL:
        return True
    anchored = is_anchor(family, document_kind) or family not in ANCHOR_KINDS
    return anchored if stage == ANCHORS else not anchored


def case_scope(connection: sqlite3.Connection, case_id: int, family: str) -> tuple[bool, bool]:
    """(without the Tribunal phase, without the preparatory procedure) for the documents read after the anchors."""
    acts = {row[0] for row in connection.execute(_ACTS_OF_CASE, (case_id,))}
    fast_track = family == AC and {"aprovacao_sem_restricoes_sg", "transito_em_julgado"} <= acts and not acts & _OPENS_TRIBUNAL_PHASE
    by_legitimate_body = family == CONDUTAS and connection.execute(_ORIGIN_OF_CASE, (case_id,)).fetchone() is not None
    return fast_track, by_legitimate_body
