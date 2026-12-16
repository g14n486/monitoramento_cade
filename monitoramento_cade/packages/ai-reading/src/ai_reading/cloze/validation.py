"""Checking a fill-in-the-blanks answer in code and turning it into the row the question proves.

Nothing the model says is believed before this: every blank must hold one of its options, every cited segment must exist
in the pack, a fact needs evidence, and some cited segment must contain the candidate itself (the CNAE code, the OAB
number, the entity's name). Then the question's own rule decides the row, or says why no fact follows.
"""

import json
from collections.abc import Mapping

from ai_reading.answers.validation import NO_ANSWER, REJECTED, VALID, Verdict
from ai_reading.cloze.anchors import holds_anchor
from ai_reading.cloze.blanks import ClozeQuestion


def validate_cloze_answer(pack: dict[str, object], response: dict[str, object], questions: Mapping[str, ClozeQuestion]) -> Verdict:
    question = questions.get(str(pack["variable"]))
    values, cited_ids = response.get("answer"), response.get("provas", [])
    if question is None or not isinstance(values, dict) or not isinstance(cited_ids, list):
        return Verdict(REJECTED, "resposta fora do formato das lacunas")
    if problem := _blank_problem(pack, values) or _evidence_problem(pack, cited_ids) or question.incompatibility(values):
        return Verdict(REJECTED, problem)
    derivation = question.derive(values, pack["candidato"])  # type: ignore[arg-type]
    if derivation.row is None:
        return Verdict(NO_ANSWER, f"{derivation.reason} (lacunas: {json.dumps(values, ensure_ascii=False, sort_keys=True)})")
    cited = [segment for segment in pack["trechos"] if segment["id"] in cited_ids]  # type: ignore[union-attr]
    if not cited:
        return Verdict(REJECTED, "um fato precisa de prova: cite ao menos um trecho")
    if not _holds_an_anchor(pack, cited):
        return Verdict(REJECTED, "a prova não contém o item perguntado")
    return Verdict(VALID, "", derivation.row, " ".join(str(s["texto"]) for s in cited), int(cited[0]["pagina"]), _filled_statement(pack, values))


def _filled_statement(pack: dict[str, object], values: dict[str, object]) -> str:
    """The context of a blanks answer: the statement with each blank replaced by the option picked ("O cavalo tem 4 patas")."""
    statement = str(pack["enunciado"])
    for name, value in values.items():
        statement = statement.replace(f"[{name}]", str(value))
    return statement


def _blank_problem(pack: dict[str, object], values: dict[str, object]) -> str:
    blanks: dict[str, dict[str, list[str]]] = pack["lacunas"]  # type: ignore[assignment]
    if set(values) != set(blanks):
        return f"lacunas {sorted(values)} diferentes das do pacote {sorted(blanks)}"
    wrong = [f"{name}: '{value}' não está entre {', '.join(blanks[name]['opcoes'])}" for name, value in values.items() if value not in blanks[name]["opcoes"]]
    return "; ".join(wrong)


def _evidence_problem(pack: dict[str, object], cited_ids: list[object]) -> str:
    known = {segment["id"] for segment in pack["trechos"]}  # type: ignore[union-attr]
    unknown = [str(i) for i in cited_ids if i not in known]
    return f"trechos inexistentes no pacote: {', '.join(unknown)}" if unknown else ""


def _holds_an_anchor(pack: dict[str, object], cited: list[dict[str, object]]) -> bool:
    anchors: dict[str, object] = pack["ancoras"]  # type: ignore[assignment]
    texts = [str(anchor) for anchor in anchors["textos"]]  # type: ignore[attr-defined]
    return any(holds_anchor(str(segment["texto"]), texts, bool(anchors["por_digitos"])) for segment in cited)
