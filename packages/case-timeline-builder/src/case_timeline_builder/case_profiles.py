"""Case profiles: the kind of process decides which variables make sense for it."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CaseProfile:
    name: str
    description: str


UNKNOWN_PROFILE = "desconhecido"

PROFILES: dict[str, CaseProfile] = {p.name: p for p in (
    CaseProfile("ac", "Ato de concentração (rito sumário ou ordinário, complexidade, terceiros, desfecho por decisão da SG ou do Tribunal)."),
    CaseProfile("conduta", "Investigação de conduta (PP, IA, PA): representadas, instauração, defesa e julgamento."),
    CaseProfile("apac", "Apuração de ato de concentração: a classe não significa necessariamente gun jumping."),
    CaseProfile("consulta", "Consulta concorrencial."),
    CaseProfile(UNKNOWN_PROFILE, "Tipo cadastral sem gatilho conhecido: nada é descartado, só as variáveis comuns se aplicam."),
)}

CLASS_TO_PROFILE: dict[str, str] = {"AC": "ac", "PP": "conduta", "IA": "conduta", "PA": "conduta", "APAC": "apac", "CONSULTA": "consulta"}


def profile_for_class(process_class: str) -> str:
    return CLASS_TO_PROFILE.get(process_class, UNKNOWN_PROFILE)
