"""For whom does a lawyer sign, when the rules found the OAB number but could not tie it to a party?

The code gives the OAB, the case's parties and the law firms of the dictionary; the model picks the party, in which
capacity the lawyer acts and, if the text says, the firm. Only a lawyer acting for a party of the case becomes
representation; it is weaker evidence than a power of attorney, which the rules already read.
"""

import sqlite3

from case_timeline_ai_filler.cloze.blanks import NOT_STATED, Blank, ClozeSpec, Derivation
from case_timeline_ai_filler.cloze.case_facts import party_names_by_case
from case_timeline_ai_filler.cloze.item_packs import ItemToAsk
from case_timeline_ai_filler.cloze.item_variables import LAW_FIRM_SIGNATURE_VARIABLE
from case_timeline_builder.domain.dictionaries import KIND_LAW_FIRM, Dictionaries

FOR_THE_PARTY = "advogado_da_parte"
CAPACITIES = (FOR_THE_PARTY, "advogado_de_terceiro", "outro")
ANOTHER_FIRM = "outro_escritorio"

_UNOWNED_OABS_SQL = """
SELECT o.case_id, c.normalized_number, c.formatted_number, o.value, o.matched_text, o.document_ref, o.page, o.observation_key
FROM case_timeline_observations o JOIN cases c USING (case_id)
WHERE o.kind = 'oab' AND o.subject_basis = 'nenhuma' AND o.observation_key <> '' AND o.document_ref <> ''
  AND (? = '' OR c.normalized_number = ?)
ORDER BY c.normalized_number, o.document_ref, o.page, o.value
"""


class LawFirmSignatureQuestion:
    variable = LAW_FIRM_SIGNATURE_VARIABLE
    prompt_version = "1"
    decided_fields = {"parte": (), "escritorio": ()}

    def derive(self, values: dict[str, str], candidate: dict[str, object]) -> Derivation:
        if values["qualidade"] != FOR_THE_PARTY or values["parte"] == NOT_STATED:
            return Derivation(None, "o texto não mostra o advogado atuando por uma parte do processo")
        firm = "" if values["escritorio"] in (NOT_STATED, ANOTHER_FIRM) else values["escritorio"]
        return Derivation({"oab": candidate["oab"], "parte": values["parte"], "escritorio": firm, "relacao": "representacao", "forca": "indicio"})

    def incompatibility(self, values: dict[str, str]) -> str:
        return "um advogado de terceiro não atua pela parte escolhida" if values["qualidade"] == "advogado_de_terceiro" and values["parte"] != NOT_STATED else ""


def unowned_oabs(connection: sqlite3.Connection, dictionaries: Dictionaries, normalized_number: str = "") -> list[ItemToAsk]:
    parties = party_names_by_case(connection)
    firms = tuple(entity.name for entity in dictionaries.entities if entity.kind == KIND_LAW_FIRM)
    items = []
    for row in connection.execute(_UNOWNED_OABS_SQL, (normalized_number, normalized_number)):
        spec = ClozeSpec(
            statement=f"O advogado de inscrição {row['value']} atua como {{qualidade}} em nome de {{parte}}, pelo escritório {{escritorio}}.",
            blanks=(Blank("qualidade", CAPACITIES), Blank("parte", parties.get(row["case_id"], ())),
                    Blank("escritorio", (*firms, ANOTHER_FIRM), "outro_escritorio = um escritório fora desta lista")),
            known={"processo": row["formatted_number"], "oab": row["value"], "escrita_no_texto": row["matched_text"]},
            candidate={"oab": row["value"]},
            anchors=(row["value"],), anchor_by_digits=True)
        items.append(ItemToAsk(row["normalized_number"], row["formatted_number"], row["document_ref"], int(row["page"]), row["observation_key"], spec))
    return items
