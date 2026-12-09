"""Interested parties as timeline rows: the role the kind of case suggests and the CNAEs known for each party.

Without reading the content, a party's role is a hypothesis drawn from the kind of case, and every row says so.
CNAEs come from observations tied to the party; CNAEs seen in documents where the
party is only one of several candidates are listed apart, never dropped and never claimed.
"""

from cade_core.models import StoredCase
from .observations import Observation
from .parties import Party
from .timeline_entry import FILLED, TimelineEntry

VARIABLE = "partes_interessadas"

# profile -> (role, why). "interessado" is the SEI word; the role is what the kind of case makes likely.
ROLE_BY_PROFILE: dict[str, tuple[str, str]] = {
    "ac": ("requerente", "Em ato de concentração os interessados do cabeçalho são, em regra, as notificantes; terceiros entram depois por pedido de ingresso."),
    "conduta": ("denunciante_ou_representada", "Em conduta o cabeçalho mistura denunciante e representada; só a leitura da instauração distingue."),
    "apac": ("investigada_ou_requerente", "Na apuração de ato de concentração o cabeçalho traz as partes da operação sob apuração."),
    "consulta": ("consulente", "Em consulta o interessado é quem consulta."),
    "desconhecido": ("a_classificar", "Tipo cadastral sem gatilho: o papel não pode ser sugerido."),
}


def build_party_entries(case: StoredCase, profile: str, parties: tuple[Party, ...], observations: tuple[Observation, ...]) -> tuple[TimelineEntry, ...]:
    role, why = ROLE_BY_PROFILE[profile]
    by_name = {party.name: party for party in parties}
    return tuple(_entry(case, profile, role, why, by_name[name], observations) for name in case.interested_parties if name in by_name)


def _entry(case: StoredCase, profile: str, role: str, why: str, party: Party, observations: tuple[Observation, ...]) -> TimelineEntry:
    own = [o for o in observations if o.subject == party.name]
    undecided = [o for o in observations if not o.subject and party.name in o.candidates]
    cnaes = sorted({o.value for o in own if o.kind == "cnae"})
    value = {
        "nome": party.name, "papel": role, "papel_base": f"hipotese: {why}",
        "cnaes": "|".join(cnaes), "cnaes_origem": "documento" if cnaes else "",
        "cnpj": "|".join(sorted({o.value for o in own if o.kind == "cnpj"})),
        "cnaes_candidatos": "|".join(sorted({o.value for o in undecided if o.kind == "cnae"} - set(cnaes))),
    }
    return TimelineEntry(
        variable=VARIABLE, status=FILLED, value=value, effective_date=case.registration_date, date_basis="autuacao", source_kind="case_header",
        source_ref=f"party:{party.name}", source_document_id="", source_title=party.name, document_kind="", trigger_id=f"party_role.{profile}",
        trigger_status="hypothesis", matched_text=party.name, filled_by="case-timeline-builder")
