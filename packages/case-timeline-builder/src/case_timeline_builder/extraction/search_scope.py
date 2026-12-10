"""Which documents make sense to read for each kind of case: the filter that keeps the search relevant and cheap.

Document kinds come from the title triggers. A kind listed here is read (its text); a participation is also
searched in every title and movement, which are cheap and already in the database.
"""

from case_timeline_builder.domain.case_profiles import PROFILES

CONDUCT_PROFILES = ("pp", "ia", "pa")
_PARTY_IDENTIFICATION = ("formulario_notificacao", "notificacao", "peticao", "anexo", "proposta", "parecer", "nota_tecnica", "memorial")
_ECONOMIC_WORK = ("parecer_economico", "estudo", "lista_presenca", "ata")
_REPRESENTATION = ("procuracao", "substabelecimento", "renuncia", "revogacao", "recibo_protocolo")
_ADVERSARIAL = ("defesa", "recurso", "embargos", "representacao", "denuncia", "despacho_instauracao")

# Pieces a party files through its lawyers: a law firm named in one acts for the party in the title.
FILING_DOCUMENT_KINDS = ("peticao", "defesa", "recurso", "embargos", "memorial", "formulario_notificacao", "notificacao")

# Where the authority (not a party) states its reasoning: where case law is cited. Read for citations in every profile.
DECISION_DOCUMENT_KINDS = ("nota_tecnica", "voto", "parecer", "despacho_decisorio", "despacho_sg", "parecer_economico")

# What to read to identify the parties (CNPJ, CNAE, values, cited processes), by case profile.
OBSERVATION_DOCUMENT_KINDS: dict[str, tuple[str, ...]] = {
    "ac": (*_PARTY_IDENTIFICATION, "edital", "despacho_sg", "despacho_decisorio", "despacho_conversao", "despacho_complexidade"),
    **dict.fromkeys(CONDUCT_PROFILES, (*_PARTY_IDENTIFICATION, *_ADVERSARIAL)),
    "apac": (*_PARTY_IDENTIFICATION, *_ADVERSARIAL, "despacho_sg"),
    "consulta": _PARTY_IDENTIFICATION,
    "desconhecido": _PARTY_IDENTIFICATION,
}

# What to read to find a third party, by case profile and by the kind of the third party.
PARTICIPATION_DOCUMENT_KINDS: dict[str, dict[str, tuple[str, ...]]] = {
    profile: {
        "consultoria_economica": (*_ECONOMIC_WORK, "peticao", "anexo", "formulario_notificacao", "proposta", "parecer", "nota_tecnica", *(_ADVERSARIAL if profile != "ac" else ())),
        "escritorio_de_direito": (*_REPRESENTATION, "peticao", "formulario_notificacao", "notificacao", "lista_presenca", "memorial", *(_ADVERSARIAL if profile != "ac" else ())),
    }
    for profile in PROFILES
}
