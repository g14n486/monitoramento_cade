"""Case profiles: the kind of process decides which variables make sense for it."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CaseProfile:
    name: str
    description: str


UNKNOWN_PROFILE = "desconhecido"

PROFILES: dict[str, CaseProfile] = {p.name: p for p in (
    CaseProfile("ac", "Ato de concentração (rito sumário ou ordinário, complexidade, terceiros, desfecho por decisão da SG ou do Tribunal)."),
    CaseProfile("pp", "Procedimento preparatório: triagem na SG para verificar indícios antes de arquivar ou instaurar inquérito."),
    CaseProfile("ia", "Inquérito administrativo: investigação de conduta na SG; pode ter medida preventiva e acabar em TCC ou em processo administrativo."),
    CaseProfile("pa", "Processo administrativo: fase sancionadora de conduta (inclui cartel); instrução na SG e julgamento no Tribunal."),
    CaseProfile("apac", "Apuração de ato de concentração: a classe não significa necessariamente gun jumping."),
    CaseProfile("consulta", "Consulta concorrencial."),
    CaseProfile(UNKNOWN_PROFILE, "Tipo cadastral sem gatilho conhecido: nada é descartado, só as variáveis comuns se aplicam."),
)}

# A requerimento de TCC has no profile of its own yet (one collected case): it is read as an unknown type, where nothing is discarded.
CLASS_TO_PROFILE: dict[str, str] = {"AC": "ac", "PP": "pp", "IA": "ia", "PA": "pa", "APAC": "apac", "CONSULTA": "consulta", "TCC": UNKNOWN_PROFILE}


def profile_for_class(process_class: str) -> str:
    return CLASS_TO_PROFILE.get(process_class, UNKNOWN_PROFILE)
