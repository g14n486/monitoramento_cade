"""The closed lists of a reading by document: families of procedure (art. 48 of Lei 12.529/2011), issuing bodies, fields and acts.

Every list here becomes an ``enum`` of the JSON Schema sent with the call, so the shape is guaranteed by the CLI and not by the prompt.
Which values a document may carry depends on the family of its process and on the body that issued it: the law gives each body
exclusive powers (plan, section 5.7.1), so a value the issuing body cannot produce is never offered. Representation (lawyers, firms,
consultancies) is never pruned by competence (5.7.5, item 4).
"""

from case_timeline_builder.domain.author_roles import ATTORNEYS_OFFICE, ECONOMIC_STUDIES, EXTERNAL, SUPERINTENDENCE, TRIBUNAL
from case_timeline_builder.domain.event_vocabulary import OUTCOMES

# Families of art. 48: AC (IV); conducts (I-III: PP, IA, PA, and the TCC of art. 85, which only exists in them); APAC (V) and consultation (art. 9, § 4).
AC, CONDUTAS, APAC_CONSULTA, GERAL = "ac", "condutas", "apac_consulta", "geral"
FAMILY_OF_CLASS = {"AC": AC, "PP": CONDUTAS, "IA": CONDUTAS, "PA": CONDUTAS, "TCC": CONDUTAS, "APAC": APAC_CONSULTA, "CONSULTA": APAC_CONSULTA}
FAMILIES = (AC, CONDUTAS, APAC_CONSULTA, GERAL)  # geral: a process whose class is unknown gets every field (no pruning without a basis)

# Issuing body, from the unit that registered the document (the builder's author_role).
SG, TRIBUNAL_ORGAO, PROCADE, DEE, PARTE, OUTRO = "sg", "tribunal", "procade", "dee", "parte", "outro"
BODY_OF_AUTHOR = {SUPERINTENDENCE: SG, TRIBUNAL: TRIBUNAL_ORGAO, ATTORNEYS_OFFICE: PROCADE, ECONOMIC_STUDIES: DEE, EXTERNAL: PARTE}
BODIES = (SG, TRIBUNAL_ORGAO, PROCADE, DEE, PARTE, OUTRO)

# Document categories: the consolidation's words (categoria_por_tipo_de_documento.csv); tests/test_vocabulary_between_packages.py keeps them equal.
CATEGORIES = ("peca_inicial", "manifestacao_das_partes", "parecer_economico", "parecer", "nota_tecnica", "decisao", "acordo", "despacho", "diligencia",
              "reuniao", "publicacao", "certidao", "representacao_processual", "expediente")

# Outcomes: the builder's closed list (OUTCOMES) and what only a reading can tell apart.
DECISIONS_SG_AC = ("aprovado_sem_restricoes", "impugnado_ao_tribunal")  # art. 54, I and art. 57, I-II: all the SG can decide in an AC
DECISIONS_TRIBUNAL_AC = ("aprovado_sem_restricoes", "aprovado_com_restricoes", "aprovado_com_acc", "reprovado", "embargos_julgados")  # art. 9, V and X; art. 61
DECISIONS_TRIBUNAL_CONDUTAS = ("condenacao", "arquivado", "tcc_homologado", "embargos_julgados")  # art. 9, II and V; art. 85
DECISIONS_SG_CONDUTAS = ("arquivado", "instaurado_ia", "instaurado_pa")  # art. 66, § 4; art. 67: the SG files or opens, it never condemns
DECISIONS_TRIBUNAL_CONSULTA = ("consulta_respondida", "consulta_nao_conhecida")
ALL_DECISIONS = tuple(dict.fromkeys((*OUTCOMES, *DECISIONS_SG_AC, *DECISIONS_TRIBUNAL_AC, *DECISIONS_TRIBUNAL_CONDUTAS, *DECISIONS_SG_CONDUTAS,
                                     *DECISIONS_TRIBUNAL_CONSULTA)))
RECOMMENDATIONS_SG = ("arquivamento", "condenacao")  # art. 74: the SG's opinion in a PA, apart from the Tribunal's decision

# Fields a document may assert: name -> (closed values or None for free text, families, bodies that may assert it; empty = any).
FREE = None
FIELDS: dict[str, tuple[tuple[str, ...] | None, tuple[str, ...], tuple[str, ...]]] = {
    "objeto": (FREE, (), ()),
    "setor": (FREE, (), ()),
    "situacao": (("em_instrucao", "em_julgamento", "suspenso", "encerrado", "acesso_restrito"), (), (SG, TRIBUNAL_ORGAO)),
    "fase_atual": (("superintendencia_geral", "tribunal", "cumprimento"), (), (SG, TRIBUNAL_ORGAO)),
    "origem_processo": (("notificacao_das_partes", "representacao", "denuncia", "oficio", "leniencia", "legitimado_art_66_6"), (CONDUTAS, AC, APAC_CONSULTA), ()),
    "rito": (("sumario", "ordinario"), (AC,), ()),
    "rito_convertido": (("sim",), (AC,), (SG, TRIBUNAL_ORGAO)),
    "declarado_complexo": (("sim",), (AC,), (SG,)),  # art. 56: only the SG, by a reasoned decision
    "natureza_operacao": (("aquisicao_de_controle", "aquisicao_de_participacao", "fusao", "incorporacao", "joint_venture", "contrato_associativo", "outra"),
                          (AC, APAC_CONSULTA), ()),
    "prorrogacao_prazo_ac": (("ate_60_dias_pedido_das_partes", "ate_90_dias_decisao_do_tribunal"), (AC,), (PARTE, TRIBUNAL_ORGAO, SG)),  # art. 88, § 9
    "decisao_resultado": (ALL_DECISIONS, (), (SG, TRIBUNAL_ORGAO)),
    "recomendacao_sg": (RECOMMENDATIONS_SG, (CONDUTAS,), (SG,)),
    "medida_preventiva": (("sim",), (), (SG, TRIBUNAL_ORGAO)),  # art. 84: the Superintendent or the reporting Councillor
    "conduta": (("cartel", "conduta_unilateral", "influencia_de_conduta_uniforme", "gun_jumping", "outra"), (CONDUTAS,), ()),
}
FAMILY_ONLY_DECISIONS = {(SG, AC): DECISIONS_SG_AC, (TRIBUNAL_ORGAO, AC): DECISIONS_TRIBUNAL_AC, (SG, CONDUTAS): DECISIONS_SG_CONDUTAS,
                         (TRIBUNAL_ORGAO, CONDUTAS): DECISIONS_TRIBUNAL_CONDUTAS, (TRIBUNAL_ORGAO, APAC_CONSULTA): DECISIONS_TRIBUNAL_CONSULTA}

# Acts a document performs or records, with the families they exist in (empty = any). Dated, so they make the timeline (Tabela 3).
ACTS: dict[str, tuple[str, ...]] = {
    "protocolo": (), "emenda_determinada": (AC,), "edital_publicado": (AC, APAC_CONSULTA), "aprovacao_sem_restricoes_sg": (AC,), "impugnacao_sg": (AC,),
    "declaracao_complexidade": (AC,), "pedido_prorrogacao_prazo": (AC,), "prorrogacao_prazo": (AC,), "conversao_rito": (AC,), "recurso_de_terceiro": (AC,),
    "avocacao": (AC, CONDUTAS), "distribuicao_relator": (), "inclusao_em_pauta": (), "julgamento_tribunal": (), "acc_celebrado": (AC,),
    "instauracao_pp": (CONDUTAS,), "instauracao_ia": (CONDUTAS,), "instauracao_pa": (CONDUTAS,), "notificacao_para_defesa": (CONDUTAS,),
    "encerramento_instrucao": (CONDUTAS,), "relatorio_sg_art_74": (CONDUTAS,), "parecer_procade": (), "pedido_medida_preventiva": (),
    "medida_preventiva_adotada": (), "tcc_proposto": (CONDUTAS,), "tcc_homologado": (CONDUTAS,), "arquivamento": (CONDUTAS, APAC_CONSULTA),
    "consulta_respondida": (APAC_CONSULTA,), "embargos_opostos": (), "transito_em_julgado": (), "publicacao_dou": (), "outro": (),
}
PARTY_ROLES = ("requerente", "representante", "representada", "denunciante", "terceiro_interessado", "compromissaria", "consulente", "outra")
QUALIFICATIONS = ("habilitada", "pedido_de_habilitacao", "nao_informada")
CITATION_RELATIONS = ("precedente", "processo_relacionado", "apartado", "anexado", "outro")


def family_of(case_class: str) -> str:
    return FAMILY_OF_CLASS.get(case_class.upper(), GERAL)


def body_of(author_role: str) -> str:
    return BODY_OF_AUTHOR.get(author_role, OUTRO)


def fields_for(family: str, body: str) -> dict[str, tuple[str, ...] | None]:
    """The fields a document of this family, issued by this body, may assert, with their allowed values (the competence pruning, 5.7.1)."""
    allowed: dict[str, tuple[str, ...] | None] = {}
    for name, (values, families, bodies) in FIELDS.items():
        if family != GERAL and families and family not in families:
            continue
        if bodies and body not in bodies:
            continue
        if name == "decisao_resultado":
            values = FAMILY_ONLY_DECISIONS.get((body, family), ALL_DECISIONS if family == GERAL else ())
            if not values:
                continue
        allowed[name] = values
    return allowed


def acts_for(family: str) -> tuple[str, ...]:
    return tuple(act for act, families in ACTS.items() if family == GERAL or not families or family in families)
