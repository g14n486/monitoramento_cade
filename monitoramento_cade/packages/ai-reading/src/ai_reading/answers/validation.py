"""Checks an answer against the pack it answers, in code: nothing a model says is believed before this."""

from dataclasses import dataclass

from document_text.matching import normalize_for_matching
from ai_reading.answers.schemas import SCHEMAS_BY_VARIABLE, AnswerField

MIN_QUOTE_CHARS = 20
_UNKNOWN_NAMES = "nomes fora das partes do caso"
VALID, REJECTED, NO_ANSWER = "valida", "rejeitada", "sem_resposta"
NAMES_OUTSIDE_PARTIES = "nome_fora_das_partes"  # may be a party added later: kept for a person to check, never shown as pre-checked


@dataclass(frozen=True, slots=True)
class Verdict:
    status: str
    reason: str = ""
    answer: dict[str, object] | None = None
    quote: str = ""  # the proof: copied word for word from the page (or, for blanks, the cited segments)
    page: int = 0
    context: str = ""  # what the proof shows, in one sentence: the model's for a question pack, the filled statement for blanks


def validate_answer(pack: dict[str, object], response: dict[str, object]) -> Verdict:
    """``valida`` only when the fields are the schema's, each value is allowed, and the quote is literally on the stated page."""
    if response.get("answer") is None:
        return Verdict(NO_ANSWER, str(response.get("reason", "")))
    schema = SCHEMAS_BY_VARIABLE.get(str(pack["variable"]))
    answer = response["answer"]
    if schema is None or not isinstance(answer, dict):
        return Verdict(REJECTED, "resposta fora do formato")
    if set(answer) != set(schema.field_names):
        return Verdict(REJECTED, f"campos {sorted(answer)} diferentes dos do esquema {sorted(schema.field_names)}")
    unknown_names = []
    for field in schema.fields:
        if problem := _field_problem(field, answer[field.name], pack["case"].get("parties", [])):  # type: ignore[attr-defined]
            if not problem.startswith(_UNKNOWN_NAMES):
                return Verdict(REJECTED, problem)
            unknown_names.append(problem)
    verdict = _checked_quote(pack, response, answer)
    if unknown_names and verdict.status == VALID:
        return Verdict(NAMES_OUTSIDE_PARTIES, "; ".join(unknown_names), answer, verdict.quote, verdict.page, verdict.context)
    return verdict


def _field_problem(field: AnswerField, value: object, parties: list[str]) -> str:
    if field.party_list:
        names = value if isinstance(value, list) and value and all(isinstance(n, str) for n in value) else None
        if names is None:
            return f"{field.name}: esperada uma lista de nomes"
        known = {normalize_for_matching(p) for p in parties}
        unknown = [n for n in names if normalize_for_matching(n) not in known]
        return f"{_UNKNOWN_NAMES} ({field.name}): {', '.join(unknown)}" if unknown else ""
    return "" if value in field.allowed else f"{field.name}: '{value}' não está entre {', '.join(field.allowed)}"


def _checked_quote(pack: dict[str, object], response: dict[str, object], answer: dict[str, object]) -> Verdict:
    quote, page = str(response.get("quote", "")).strip(), response.get("page")
    if len(quote) < MIN_QUOTE_CHARS:
        return Verdict(REJECTED, f"trecho ausente ou curto (mínimo {MIN_QUOTE_CHARS} caracteres)")
    pages = {p["page"]: p["text"] for p in pack["pages"]}  # type: ignore[union-attr]
    if not isinstance(page, int) or page not in pages:
        return Verdict(REJECTED, f"página {page!r} não está no pacote (páginas: {sorted(pages)})")
    if _squeeze(quote) not in _squeeze(pages[page]):
        return Verdict(REJECTED, "o trecho não aparece literalmente na página indicada")
    return Verdict(VALID, "", answer, quote, page, str(response.get("contexto", "")).strip())


def _squeeze(text: str) -> str:
    return " ".join(normalize_for_matching(text).split())
