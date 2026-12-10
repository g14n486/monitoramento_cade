"""Whose activity is a CNAE the rules found without an owner (``subject_basis = nenhuma``)?

The code gives the code, its sector and the case's parties; the model picks the party and how the code is cited. A CNAE
quoted as the relevant market of the analysis is not the activity of a party, so it yields no owner.
"""

import sqlite3

from case_timeline_ai_filler.cloze.blanks import NOT_STATED, Blank, ClozeSpec, Derivation
from case_timeline_ai_filler.cloze.case_facts import party_names_by_case
from case_timeline_ai_filler.cloze.item_packs import ItemToAsk
from case_timeline_ai_filler.cloze.item_variables import CNAE_OWNER_VARIABLE
from case_timeline_builder.domain.dictionaries import Dictionaries

ANOTHER_COMPANY = "outra_empresa"
RELEVANT_MARKET = "mercado_relevante"
ROLES = ("principal", "secundaria", "do_grupo_economico", RELEVANT_MARKET)

_UNOWNED_CNAES_SQL = """
SELECT o.case_id, c.normalized_number, c.formatted_number, o.value, o.document_ref, o.page, o.observation_key
FROM case_timeline_observations o JOIN cases c USING (case_id)
WHERE o.kind = 'cnae' AND o.subject_basis = 'nenhuma' AND o.observation_key <> '' AND o.document_ref <> ''
  AND (? = '' OR c.normalized_number = ?)
ORDER BY c.normalized_number, o.document_ref, o.page, o.value
"""


class CnaeOwnerQuestion:
    variable = CNAE_OWNER_VARIABLE
    prompt_version = "1"
    decided_fields = {"parte": (), "papel": tuple(r for r in ROLES if r != RELEVANT_MARKET)}

    def derive(self, values: dict[str, str], candidate: dict[str, object]) -> Derivation:
        if values["parte"] in (NOT_STATED, ANOTHER_COMPANY):
            return Derivation(None, "o texto não liga o código a uma parte do processo")
        if values["papel"] == RELEVANT_MARKET:
            return Derivation(None, "o código descreve o mercado analisado, não a atividade da parte")
        return Derivation({"cnae": candidate["cnae"], "parte": values["parte"], "papel": values["papel"]})

    def incompatibility(self, values: dict[str, str]) -> str:
        return ""


def unowned_cnaes(connection: sqlite3.Connection, dictionaries: Dictionaries, normalized_number: str = "") -> list[ItemToAsk]:
    parties = party_names_by_case(connection)
    items = []
    for row in connection.execute(_UNOWNED_CNAES_SQL, (normalized_number, normalized_number)):
        sector = dictionaries.sector_of(row["value"])
        spec = ClozeSpec(
            statement=f"O código CNAE {row['value']} é atividade de {{parte}} e aparece como atividade {{papel}}.",
            blanks=(Blank("parte", (*parties.get(row["case_id"], ()), ANOTHER_COMPANY), "a empresa cuja atividade o código descreve"),
                    Blank("papel", ROLES, "do_grupo_economico = atividade de empresa do mesmo grupo; mercado_relevante = mercado analisado, não a atividade")),
            known={"processo": row["formatted_number"], "cnae": row["value"], "setor": f"{sector.section} – {sector.name}" if sector else "desconhecido"},
            candidate={"cnae": row["value"]},
            anchors=(row["value"],), anchor_by_digits=True)
        items.append(ItemToAsk(row["normalized_number"], row["formatted_number"], row["document_ref"], int(row["page"]), row["observation_key"], spec))
    return items
