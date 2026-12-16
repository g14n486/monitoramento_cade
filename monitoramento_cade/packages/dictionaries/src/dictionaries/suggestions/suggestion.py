"""A suggested change to the law firm and consultancy dictionary, with the evidence it came from and the decision of a person.

``field`` is what is added: ``entidade`` (a new entity named ``value``) or a term of an existing one (``apelido``,
``dominio``, ``pessoa``). A person writes ``aceitar`` or ``rejeitar`` in the decision; applying records ``aceita`` or
``rejeitada``. A suggestion is never deleted: the file keeps every decision, so a rejected one is not suggested again.
"""

import hashlib
from dataclasses import dataclass

from document_text.text_matching import normalize_for_matching

NEW_ENTITY = "entidade"
TERM_FIELDS = ("apelido", "dominio", "pessoa")
FIELDS = (NEW_ENTITY, *TERM_FIELDS)
PENDING, ACCEPT, REJECT, ACCEPTED, REJECTED = "", "aceitar", "rejeitar", "aceita", "rejeitada"
DECISIONS = (PENDING, ACCEPT, REJECT, ACCEPTED, REJECTED)
COLUMN_OF_FIELD = {"apelido": "apelidos", "dominio": "dominios", "pessoa": "pessoas"}


@dataclass(frozen=True, slots=True)
class Suggestion:
    entity: str
    entity_kind: str
    field: str
    value: str
    case_number: str = ""
    document: str = ""  # SEI document number
    page: int = 0
    excerpt: str = ""
    origin: str = ""  # the model and the question that suggested it, or a person
    impact_participations: int = 0
    impact_cases: int = 0
    examples: str = ""
    decision: str = PENDING
    reason: str = ""

    @property
    def key(self) -> tuple[str, str, str]:
        """What the suggestion adds, spelling aside: the same key is the same suggestion."""
        return (normalize_for_matching(self.entity), self.field, normalize_for_matching(self.value))

    @property
    def suggestion_id(self) -> str:
        return hashlib.sha256("|".join(self.key).encode("utf-8")).hexdigest()[:10]

    @property
    def evidence(self) -> str:
        return f"processo {self.case_number}, documento {self.document}, p. {self.page}: {self.excerpt}"
