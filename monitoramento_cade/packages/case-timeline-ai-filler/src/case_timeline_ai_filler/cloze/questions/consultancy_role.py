"""What a consultancy of the dictionary is doing where the rules found it only by name, or tied it to a party only by sharing a document.

The model classifies the mention (author of a study presented by a party, cited by a party, cited by the CADE, another
mention) and names the party when the text does. Only an authored study with a party becomes economic advice; the rest
stays a mention, now with its kind.
"""

import sqlite3

from case_timeline_builder.extraction.third_parties.mention_roles import AUTHOR
from case_timeline_ai_filler.cloze.blanks import NOT_STATED, Blank, ClozeSpec, Derivation
from case_timeline_ai_filler.cloze.case_facts import party_names_by_case
from case_timeline_ai_filler.cloze.item_packs import ItemToAsk
from case_timeline_ai_filler.cloze.item_variables import CONSULTANCY_ROLE_VARIABLE

ROLES = (AUTHOR, "citada_pela_parte", "citada_pelo_cade", "outra_mencao")
ECONOMIC_ADVICE, MENTION = "assessoria_economica", "mencao"

# The weak ties: a bare mention, or a party linked only because both appear in the same document. One question per entity, document and page.
_WEAK_MENTIONS_SQL = """
SELECT p.case_id, c.normalized_number, c.formatted_number, p.entity_name, p.document_ref, p.page, group_concat(DISTINCT p.matched_text) AS matched
FROM case_timeline_participations p JOIN cases c USING (case_id)
JOIN case_timeline_entities e ON e.name = p.entity_name AND e.kind = 'consultoria_economica'
WHERE p.document_ref <> '' AND (p.relation = 'mencao' OR p.party_basis IN ('mesmo_documento', 'indeterminado'))
  AND (? = '' OR c.normalized_number = ?)
GROUP BY p.case_id, p.entity_name, p.document_ref, p.page
ORDER BY c.normalized_number, p.document_ref, p.page, p.entity_name
"""


class ConsultancyRoleQuestion:
    variable = CONSULTANCY_ROLE_VARIABLE
    prompt_version = "2"  # 2: the author is called autor_do_parecer, as in the participations
    decided_fields = {"papel": ROLES, "parte": ()}

    def derive(self, values: dict[str, str], candidate: dict[str, object]) -> Derivation:
        if values["papel"] == NOT_STATED:
            return Derivation(None, "o texto não diz o que a consultoria fez")
        party = "" if values["parte"] == NOT_STATED else values["parte"]
        relation = ECONOMIC_ADVICE if values["papel"] == AUTHOR else MENTION
        return Derivation({"entidade": candidate["entidade"], "relacao": relation, "papel": values["papel"], "parte": party})

    def incompatibility(self, values: dict[str, str]) -> str:
        return "o Cade citar a consultoria não a liga a uma parte" if values["papel"] == "citada_pelo_cade" and values["parte"] != NOT_STATED else ""


def weak_consultancy_mentions(connection: sqlite3.Connection, normalized_number: str = "") -> list[ItemToAsk]:
    parties = party_names_by_case(connection)
    items = []
    for row in connection.execute(_WEAK_MENTIONS_SQL, (normalized_number, normalized_number)):
        matched = tuple(sorted(set(str(row["matched"]).split(","))))
        spec = ClozeSpec(
            statement=f"Nestes trechos, {row['entity_name']} aparece como {{papel}}, a serviço de {{parte}}.",
            blanks=(Blank("papel", ROLES, f"{AUTHOR} = assina ou elaborou o parecer ou estudo econômico apresentado"),
                    Blank("parte", parties.get(row["case_id"], ()), "a parte para quem a consultoria trabalhou, se o texto disser")),
            known={"processo": row["formatted_number"], "consultoria": row["entity_name"], "encontrada_no_texto_como": list(matched)},
            candidate={"entidade": row["entity_name"]},
            anchors=matched)
        key = f"consultoria:{row['entity_name']}:p{row['page']}"
        items.append(ItemToAsk(row["normalized_number"], row["formatted_number"], row["document_ref"], int(row["page"]), key, spec))
    return items
