"""One comparable label per stored answer, so answers can be compared with each other and with a person's reading.

A fact is labelled by its fields in alphabetical order (``autor=sg|rito=ordinario``); an answer with no fact is ``sem_fato``;
an answer the code refused is ``rejeitada``. Two answers agree when their labels are equal.
"""

NO_FACT, REJECTED_LABEL = "sem_fato", "rejeitada"
_WITH_A_FACT = ("valida", "promovida", "nome_fora_das_partes")

ItemKey = tuple[str, str, str]  # (case number, variable, source_ref)


def answer_label(proposal: dict[str, object]) -> str:
    if proposal["status"] in _WITH_A_FACT and proposal["answer"]:
        return fact_label(proposal["answer"])  # type: ignore[arg-type]
    return REJECTED_LABEL if proposal["status"] == "rejeitada" else NO_FACT


def fact_label(fields: dict[str, object]) -> str:
    return "|".join(f"{name}={str(value).strip()}" for name, value in sorted(fields.items()))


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
