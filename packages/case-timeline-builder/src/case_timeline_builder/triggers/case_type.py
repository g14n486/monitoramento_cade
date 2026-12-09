"""Triggers read from the cadastral type ("Finalístico: Ato de Concentração Ordinário").

The cadastral type is the type *at collection time* (the SEI keeps no record of type changes in the
movements), so these fills carry the collection date. The rite *history* comes from the acts that
change it, listed as rows to fill from specific documents (P-04).
"""

from ..trigger import Trigger
from .factory import case_type_trigger, fill


def _type(name: str, regex: str, why: str, fills, *, real=(), synthetic=(), supersedes=()) -> Trigger:
    return case_type_trigger(name, regex, why, ("P-02", "P-03", "P-04"), fills, real=real, synthetic=synthetic, supersedes=supersedes)


CASE_TYPE_TRIGGERS: tuple[Trigger, ...] = (
    _type("ato_concentracao_ordinario", r"ato de concentracao ordinario", "AC cadastrado como ordinário.",
          (fill("classe_processual", {"classe": "AC"}), fill("natureza", {"natureza": "ato_de_concentracao"}), fill("rito", {"rito": "ordinario"})),
          real=("Finalístico: Ato de Concentração Ordinário",)),
    _type("ato_concentracao_sumario", r"ato de concentracao sumario", "AC cadastrado como sumário.",
          (fill("classe_processual", {"classe": "AC"}), fill("natureza", {"natureza": "ato_de_concentracao"}), fill("rito", {"rito": "sumario"})),
          synthetic=("Finalístico: Ato de Concentração Sumário",)),
    _type("procedimento_preparatorio", r"procedimento preparatorio", "PP: a classe não determina a natureza da conduta.",
          (fill("classe_processual", {"classe": "PP"}),), synthetic=("Finalístico: Procedimento Preparatório de Inquérito Administrativo",),
          supersedes=("case_type.inquerito_administrativo",)),
    _type("inquerito_administrativo", r"inquerito administrativo", "IA: a classe não determina a natureza da conduta.",
          (fill("classe_processual", {"classe": "IA"}),), synthetic=("Finalístico: Inquérito Administrativo",)),
    _type("processo_administrativo", r"processo administrativo para imposicao", "PA de infração à ordem econômica.",
          (fill("classe_processual", {"classe": "PA"}),), synthetic=("Finalístico: Processo Administrativo para Imposição de Sanções",)),
    _type("apac", r"apuracao de ato de concentracao", "APAC: não significa necessariamente gun jumping.",
          (fill("classe_processual", {"classe": "APAC"}), fill("natureza", {"natureza": "apac"})),
          synthetic=("Finalístico: Processo Administrativo de Apuração de Ato de Concentração",)),
    _type("consulta", r"\bconsulta\b", "Consulta concorrencial.",
          (fill("classe_processual", {"classe": "CONSULTA"}), fill("natureza", {"natureza": "consulta_concorrencial"})),
          synthetic=("Finalístico: Consulta",)),
)
