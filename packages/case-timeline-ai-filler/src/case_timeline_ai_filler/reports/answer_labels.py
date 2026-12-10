"""One comparable label per answer, so answers can be compared with each other and with a person's reading.

Only the fields the model's picks decide are compared (``decided_fields`` of each blanks question): the rest of the row is
fixed by the item (the CNAE code, the OAB, the entity) and would only add spelling mismatches. Values are compared without
case, accents or extra spaces; an empty value (a party the text does not name) is left out. A fact is labelled by those
fields in alphabetical order (``papel=principal|parte=empresa a s.a.``); an answer with no fact is ``sem_fato``; an
answer the code refused is ``rejeitada``. Variables of the pages format compare every field of the answer.
"""

from text_tools.text_matching import normalize_for_matching
from case_timeline_ai_filler.cloze.registry import CLOZE_QUESTIONS

NO_FACT, REJECTED_LABEL = "sem_fato", "rejeitada"
_WITH_A_FACT = ("valida", "promovida", "nome_fora_das_partes")
DECIDED_FIELDS: dict[str, dict[str, tuple[str, ...]]] = {variable: question.decided_fields for variable, question in CLOZE_QUESTIONS.items()}

ItemKey = tuple[str, str, str]  # (case number, variable, source_ref)


def answer_label(proposal: dict[str, object]) -> str:
    if proposal["status"] in _WITH_A_FACT and proposal["answer"]:
        decided = DECIDED_FIELDS.get(str(proposal["variable"]))
        answer: dict[str, object] = proposal["answer"]  # type: ignore[assignment]
        return fact_label({name: value for name, value in answer.items() if decided is None or name in decided})
    return REJECTED_LABEL if proposal["status"] == "rejeitada" else NO_FACT


def gold_label(variable: str, written: str) -> str:
    """What a person wrote (``campo=valor``, several joined by ``|``, or ``sem_fato``) as a label; a ValueError says what is wrong."""
    if written.strip() == NO_FACT:
        return NO_FACT
    fields = {}
    for part in written.split("|"):
        name, equals, value = part.partition("=")
        if not equals or not name.strip() or not value.strip():
            raise ValueError(f"escreva campo=valor (vários separados por |) ou {NO_FACT}; recebido '{written}'")
        fields[name.strip().lower()] = value.strip()
    decided = DECIDED_FIELDS.get(variable)
    unknown = sorted(set(fields) - set(decided)) if decided is not None else []
    if unknown:
        raise ValueError(f"{', '.join(unknown)} não é decidido pela pergunta {variable}; os campos são: {', '.join(decided)}")  # type: ignore[arg-type]
    return fact_label(fields)


def fields_to_answer(variable: str) -> str:
    """For the gold standard template: the fields to write and, when closed, their values (``rito: sumario | ordinario``)."""
    decided = DECIDED_FIELDS.get(variable)
    if decided is None:
        return "os campos da resposta da variável"
    return "; ".join(f"{name}: {' | '.join(values)}" if values else name for name, values in decided.items())


def fact_label(fields: dict[str, object]) -> str:
    kept = {name: normalize_for_matching(str(value)).strip() for name, value in fields.items() if str(value).strip()}
    return "|".join(f"{name}={value}" for name, value in sorted(kept.items()))


def is_fact(label: str) -> bool:
    return label not in (NO_FACT, REJECTED_LABEL)


def producer_of_proposal(proposal: dict[str, object]) -> str:
    """Who answered, as compared: the model (with its effort, when recorded) and the prompt version, which carries the protocol."""
    effort = f" ({proposal['effort']})" if proposal.get("effort") else ""
    return f"{proposal['model']}{effort} · v{proposal['prompt_version']}"


def item_of(proposal: dict[str, object]) -> ItemKey:
    return (str(proposal["case_number"]), str(proposal["variable"]), str(proposal["source_ref"]))


def labels_by_producer(proposals: list[dict[str, object]]) -> dict[str, dict[ItemKey, str]]:
    """Current answers only (a stale one was about another version of the document); the last one listed wins for an item."""
    labels: dict[str, dict[ItemKey, str]] = {}
    for proposal in proposals:
        if not proposal["stale"]:
            labels.setdefault(producer_of_proposal(proposal), {})[item_of(proposal)] = answer_label(proposal)
    return labels
