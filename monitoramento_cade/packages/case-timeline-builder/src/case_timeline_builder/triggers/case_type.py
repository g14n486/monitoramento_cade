"""Triggers read from the cadastral type ("Finalístico: Ato de Concentração Ordinário").

The cadastral type is the type *at collection time* (the SEI keeps no record of type changes in the
movements), so these fills carry the collection date. The rite *history* comes from the acts that
change it, listed as rows to fill from specific documents (P-04).
"""

from case_timeline_builder.domain.event_vocabulary import CASE_TYPE_AT_COLLECTION
from case_timeline_builder.domain.trigger import Trigger
from case_timeline_builder.triggers.factory import case_type_trigger, event, fill


def _type(name: str, regex: str, why: str, fills, *, attribute: str, to_value: str, real=(), synthetic=(), supersedes=(), negatives=()) -> Trigger:
    """Besides the variable rows, the type is a (weak, collection-dated) event: where the case stood when it was collected."""
    return case_type_trigger(name, regex, why, ("P-02", "P-03", "P-04", "P-29"), fills, real=real, synthetic=synthetic, supersedes=supersedes, negatives=negatives,
                             events=(event(CASE_TYPE_AT_COLLECTION, attribute, to_value),))


CASE_TYPE_TRIGGERS: tuple[Trigger, ...] = (
    _type("ato_concentracao_ordinario", r"ato de concentracao ordinario", "AC cadastrado como ordinário.",
          (fill("classe_processual", {"classe": "AC"}), fill("natureza", {"natureza": "ato_de_concentracao"}), fill("rito", {"rito": "ordinario"})),
          attribute="rito", to_value="ordinario", real=("Finalístico: Ato de Concentração Ordinário",)),
    _type("ato_concentracao_sumario", r"ato de concentracao sumario", "AC cadastrado como sumário.",
          (fill("classe_processual", {"classe": "AC"}), fill("natureza", {"natureza": "ato_de_concentracao"}), fill("rito", {"rito": "sumario"})),
          attribute="rito", to_value="sumario", real=("Finalístico: Ato de Concentração Sumário",)),
    _type("procedimento_preparatorio", r"procedimento preparatorio", "PP: a classe não determina a natureza da conduta.",
          (fill("classe_processual", {"classe": "PP"}),), attribute="classe", to_value="PP", real=("Finalístico: Procedimento Preparatório",),
          synthetic=("Finalístico: Procedimento Preparatório de Inquérito Administrativo",),
          supersedes=("case_type.inquerito_administrativo",)),
    _type("inquerito_administrativo", r"inquerito administrativo", "IA: a classe não determina a natureza da conduta.",
          (fill("classe_processual", {"classe": "IA"}),), attribute="classe", to_value="IA", real=("Finalístico: Inquérito Administrativo",)),
    _type("processo_administrativo", r"processo administrativo(?:\s*$|\s+para imposicao)", "PA de infração à ordem econômica.",
          (fill("classe_processual", {"classe": "PA"}),), attribute="classe", to_value="PA", real=("Finalístico: Processo Administrativo",),
          synthetic=("Finalístico: Processo Administrativo para Imposição de Sanções",), negatives=("Finalístico: Processo Administrativo de Apuração de Ato de Concentração",)),
    _type("apac", r"apuracao de ato de concentracao", "APAC: não significa necessariamente gun jumping.",
          (fill("classe_processual", {"classe": "APAC"}), fill("natureza", {"natureza": "apac"})),
          attribute="classe", to_value="APAC", synthetic=("Finalístico: Processo Administrativo de Apuração de Ato de Concentração",)),
    _type("consulta", r"\bconsulta\b(?!\s+interna)", "Consulta concorrencial. A consulta interna é institucional (pergunta de uma unidade do CADE a outra), não de um administrado.",
          (fill("classe_processual", {"classe": "CONSULTA"}), fill("natureza", {"natureza": "consulta_concorrencial"})),
          attribute="classe", to_value="CONSULTA", synthetic=("Finalístico: Consulta",), negatives=("Institucional: Consulta Interna",)),
    _type("requerimento_tcc", r"requerimento de tcc\b", "Requerimento de TCC: autuado à parte, ligado ao IA ou PA da conduta; não tem rito nem perfil próprio (lê-se tudo).",
          (fill("classe_processual", {"classe": "TCC"}),), attribute="classe", to_value="TCC", real=("Finalístico: Requerimento de TCC",)),
)
