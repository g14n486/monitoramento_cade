"""Which documents make sense to read for each kind of case: the filter that keeps the search relevant and cheap.

Document kinds come from the title triggers. What each profile reads is the table ``leitura_por_perfil.csv``
(``reading_table``); a participation is also searched in every title and movement, which are cheap and already in
the database. The two lists below hold for every profile.
"""

from importlib.resources import files

from case_timeline_builder.domain.case_profiles import PROFILES
from case_timeline_builder.extraction.reading_table import load_reading_table

READING_TABLE = load_reading_table(files(__package__) / "leitura_por_perfil.csv", tuple(PROFILES))

# What to read to identify the parties (CNPJ, CNAE, values, cited processes), by case profile.
OBSERVATION_DOCUMENT_KINDS: dict[str, tuple[str, ...]] = READING_TABLE.party_identification

# What to read to find a third party, by case profile and by the kind of the third party.
PARTICIPATION_DOCUMENT_KINDS: dict[str, dict[str, tuple[str, ...]]] = READING_TABLE.third_parties

# Pieces a party files through its lawyers: a law firm named in one acts for the party in the title.
FILING_DOCUMENT_KINDS = ("peticao", "defesa", "recurso", "embargos", "memorial", "formulario_notificacao", "notificacao")

# Where the authority (not a party) states its reasoning: where case law is cited. Read for citations in every profile.
DECISION_DOCUMENT_KINDS = ("nota_tecnica", "voto", "parecer", "despacho_decisorio", "despacho_sg", "parecer_economico")
