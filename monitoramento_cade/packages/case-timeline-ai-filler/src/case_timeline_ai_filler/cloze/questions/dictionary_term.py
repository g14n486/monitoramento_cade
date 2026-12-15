"""Discovering what the law firm and consultancy dictionary is missing: another name of an entity, or its e-mail domain.

The code finds, on the pages where the rules already found an entity, the terms it might be missing (``term_candidates``);
the model only says whether each one belongs to that entity. A confirmed term is never written into the dictionary: it
becomes a suggestion in ``dict/sugestoes.csv``, which a person accepts or rejects.
"""

import sqlite3

from cade_case_store.case_repository import CaseRepository
from case_timeline_ai_filler.cloze.blanks import NOT_STATED, Blank, ClozeSpec, Derivation
from case_timeline_ai_filler.cloze.item_packs import ItemToAsk
from case_timeline_ai_filler.cloze.item_variables import DICTIONARY_TERM_VARIABLE
from case_timeline_ai_filler.cloze.term_candidates import NAME, TermCandidate, term_candidates
from case_timeline_ai_filler.packs.case_protocols import ProtocolsByCase
from case_timeline_builder.domain.dictionaries import Dictionaries, Entity
from case_timeline_builder.extraction.case_documents import TextReader
from case_timeline_builder.extraction.document_text import OK

ANOTHER_NAME, ITS_DOMAIN = "outro_nome_da_entidade", "dominio_da_entidade"
_RELATIONS = {NAME: (ANOTHER_NAME, "nome_de_outra_organizacao"), "dominio": (ITS_DOMAIN, "dominio_de_outra_organizacao")}
_FIELD_OF_RELATION = {ANOTHER_NAME: "apelido", ITS_DOMAIN: "dominio"}

# The pages where the rules found an entity of the dictionary in a document's text.
_PAGES_WITH_AN_ENTITY_SQL = """
SELECT DISTINCT c.normalized_number, c.formatted_number, p.entity_name, p.document_ref, p.page
FROM case_timeline_participations p JOIN cases c USING (case_id)
WHERE p.document_ref <> '' AND p.page > 0 AND p.entity_name IS NOT NULL AND (? = '' OR c.normalized_number = ?)
ORDER BY c.normalized_number, p.document_ref, p.page, p.entity_name
"""


class DictionaryTermQuestion:
    variable = DICTIONARY_TERM_VARIABLE
    prompt_version = "1"
    decided_fields = {"campo": tuple(_FIELD_OF_RELATION.values())}

    def derive(self, values: dict[str, str], candidate: dict[str, object]) -> Derivation:
        field = _FIELD_OF_RELATION.get(values["relacao"])
        if field is None:
            reason = "o texto não diz de quem é o termo" if values["relacao"] == NOT_STATED else "o termo é de outra organização"
            return Derivation(None, reason)
        return Derivation({"entidade": candidate["entidade"], "tipo_entidade": candidate["tipo_entidade"], "campo": field, "valor": candidate["valor"]})

    def incompatibility(self, values: dict[str, str]) -> str:
        return ""


def dictionary_term_items(connection: sqlite3.Connection, dictionaries: Dictionaries, normalized_number: str, read_text: TextReader) -> list[ItemToAsk]:
    entities = {entity.name: entity for entity in dictionaries.entities}
    protocols = ProtocolsByCase(CaseRepository(connection))
    items, asked = [], set()
    for row in connection.execute(_PAGES_WITH_AN_ENTITY_SQL, (normalized_number, normalized_number)):
        entity, protocol = entities.get(row["entity_name"]), protocols.of(row["normalized_number"], row["document_ref"])
        if entity is None or protocol is None or protocol.is_cancelled or not protocol.current_file_path:
            continue
        text = read_text(protocol)
        if text.status != OK or row["page"] > len(text.pages):
            continue
        for candidate in term_candidates(text.pages[row["page"] - 1], entity, dictionaries):
            key = f"descoberta:{entity.name}:{candidate.form}:{candidate.value}"
            if (row["normalized_number"], key) not in asked:
                asked.add((row["normalized_number"], key))
                items.append(ItemToAsk(row["normalized_number"], row["formatted_number"], row["document_ref"], int(row["page"]), key,
                                       _spec(entity, candidate, row["formatted_number"])))
    return items


def _spec(entity: Entity, candidate: TermCandidate, case_number: str) -> ClozeSpec:
    what = "o nome" if candidate.form == NAME else "o domínio de e-mail"
    return ClozeSpec(
        statement=f"Nestes trechos, {what} «{candidate.value}» é {{relacao}} ({entity.name}).",
        blanks=(Blank("relacao", _RELATIONS[candidate.form], f"{_RELATIONS[candidate.form][0]} = é de {entity.name}, não de outra empresa, escritório ou órgão"),),
        known={"processo": case_number, "entidade": entity.name, "nomes_conhecidos": [entity.name, *entity.aliases],
               "dominios_conhecidos": list(entity.domains), "termo_encontrado": candidate.value},
        candidate={"entidade": entity.name, "tipo_entidade": entity.kind, "valor": candidate.value},
        anchors=(candidate.value,))
