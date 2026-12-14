"""Interested parties as timeline rows: the role the kind of case suggests and the CNAEs known for each party.

Without reading the content, a party's role is a hypothesis drawn from the kind of case, and every row says so.
CNAEs come from observations tied to the party; CNAEs seen in documents where the
party is only one of several candidates are listed apart, never dropped and never claimed.
"""

from cade_case_store.models import StoredCase
from case_timeline_builder.extraction.values.observations import Observation
from case_timeline_builder.extraction.parties.parties import Party
from case_timeline_builder.extraction.parties.party_roles import PartyRole, latest_role_by_party
from case_timeline_builder.domain.source_records import SourceKind
from case_timeline_builder.domain.timeline_entry import FILLED, TimelineEntry
from case_timeline_builder.domain.trigger import TriggerStatus

VARIABLE = "partes_interessadas"

TO_CLASSIFY = "a_classificar"
_GRANTOR_WHY = ("Outorgante de procuração: é parte, mas o instrumento não diz o lado (requerente, representada, terceiro); "
                "só a legenda de um despacho ou o pedido de ingresso dizem.")


# profile -> (role, why). "interessado" is the SEI word; the role is what the kind of case makes likely.
ROLE_BY_PROFILE: dict[str, tuple[str, str]] = {
    "ac": ("requerente", "Em ato de concentração os interessados do cabeçalho são, em regra, as notificantes; terceiros entram depois por pedido de ingresso."),
    "pp": ("denunciante_ou_representada", "No procedimento preparatório o cabeçalho mistura denunciante e representada; só a leitura da representação distingue."),
    "ia": ("denunciante_ou_representada", "No inquérito o cabeçalho mistura denunciante e representada; só a leitura da instauração distingue."),
    "pa": ("denunciante_ou_representada", "No processo administrativo o cabeçalho mistura denunciante e representada; só a leitura da instauração distingue."),
    "apac": ("investigada_ou_requerente", "Na apuração de ato de concentração o cabeçalho traz as partes da operação sob apuração."),
    "consulta": ("consulente", "Em consulta o interessado é quem consulta."),
    "desconhecido": (TO_CLASSIFY, "Tipo cadastral sem gatilho: o papel não pode ser sugerido."),
}


def party_role_and_basis(profile: str, party_name: str, proven: dict[str, PartyRole]) -> tuple[str, str, bool]:
    """(role, basis, proven by a document): the caption's role when a document names the party, else the hypothesis of the kind of case."""
    if party_name in proven:
        return *_proven_role(proven[party_name]), True
    role, why = ROLE_BY_PROFILE[profile]
    return role, f"hipotese: {why}", False


def grantor_role_and_basis(party_name: str, proven: dict[str, PartyRole]) -> tuple[str, str]:
    """A party found only as the grantor of a power of attorney: the caption's role if a document names it, else to be classified."""
    return _proven_role(proven[party_name]) if party_name in proven else (TO_CLASSIFY, f"hipotese: {_GRANTOR_WHY}")


def _proven_role(found: PartyRole) -> tuple[str, str]:
    return found.role, f"documento: {found.document_title} (SEI {found.sei_document_id}), página {found.page}"


def build_party_entries(case: StoredCase, profile: str, parties: tuple[Party, ...], observations: tuple[Observation, ...],
                        party_roles: tuple[PartyRole, ...] = ()) -> tuple[TimelineEntry, ...]:
    by_name = {party.name: party for party in parties}
    proven = latest_role_by_party(party_roles)
    return tuple(_entry(case, profile, *party_role_and_basis(profile, name, proven), by_name[name], observations) for name in case.interested_parties if name in by_name)


def _entry(case: StoredCase, profile: str, role: str, basis: str, is_proven: bool, party: Party, observations: tuple[Observation, ...]) -> TimelineEntry:
    own = [o for o in observations if o.subject == party.name]
    undecided = [o for o in observations if not o.subject and party.name in o.candidates]
    cnaes = sorted({o.value for o in own if o.kind == "cnae"})
    value = {
        "nome": party.name, "papel": role, "papel_base": basis,
        "cnaes": "|".join(cnaes), "cnaes_origem": "documento" if cnaes else "",
        "cnpj": "|".join(sorted({o.value for o in own if o.kind == "cnpj"})),
        "cnaes_candidatos": "|".join(sorted({o.value for o in undecided if o.kind == "cnae"} - set(cnaes))),
    }
    return TimelineEntry(
        variable=VARIABLE, status=FILLED, value=value, effective_date=case.registration_date, date_basis="autuacao", source_kind=SourceKind.CASE_HEADER.value,
        source_ref=f"party:{party.name}", source_document_id="", source_title=party.name, document_kind="", trigger_id="party_role.caption" if is_proven else f"party_role.{profile}",
        trigger_status=(TriggerStatus.OBSERVED if is_proven else TriggerStatus.HYPOTHESIS).value, matched_text=party.name, filled_by="case-timeline-builder")
