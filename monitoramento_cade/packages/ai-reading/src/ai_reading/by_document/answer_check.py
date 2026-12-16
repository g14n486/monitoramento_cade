"""The check in code of one reading (plan, 3 and 5.8): the answer has the shape of its schema, every segment it points at exists in the pack,
and every proof is copied word for word from the segment it cites.

The CLI already enforces the schema; it is checked again here because an answer file can come from anywhere (an older run, a person).
A reading made before proofs were asked (schema revision 1) has no ``prova``: its items are checked by their segment only.
The legal invariants (5.7.3) are not here: they need the other documents of the case, so they are SQL views of the consolidated base.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass, field

from document_text.matching import normalize_for_matching

LISTS = ("atos", "afirmacoes", "partes", "representacao", "processos_citados")
MIN_PROOF_WORDS = 2  # one word ("ordinário") is found almost anywhere; two copied in order already point at the passage


@dataclass
class Check:
    schema_ok: bool = True
    segments_valid: int = 0
    segments_asked: int = 0
    proofs_found: int = 0
    errors: list[str] = field(default_factory=list)


def proof_holds(proof: str, segment_text: str) -> bool:
    """The proof is in the segment word for word (whole words: "ovo sem" is not in "Aprovo sem"), ignoring accents, case and spacing, and has
    at least ``MIN_PROOF_WORDS`` words."""
    words = _squeeze(proof)
    return len(words.split()) >= MIN_PROOF_WORDS and re.search(rf"(?<!\w){re.escape(words)}(?!\w)", _squeeze(segment_text)) is not None


def check_reading(pack: dict[str, object], answer: object) -> Check:
    check = Check()
    _validate(answer, pack.get("esquema_conferencia") or pack["response_schema"], "$", check.errors)  # the full schema, with the limits not sent
    check.schema_ok = not check.errors
    segments = {int(segment["id"]): str(segment["texto"]) for segment in pack["trechos"]}  # type: ignore[index, union-attr]
    for where, item in proved_items(answer):
        check.segments_asked += 1
        segment = item.get("trecho_id")
        if not (isinstance(segment, int) and segment in segments):
            continue
        check.segments_valid += 1
        if "prova" not in item:
            continue
        if proof_holds(str(item["prova"]), segments[segment]):
            check.proofs_found += 1
        elif len(_squeeze(str(item["prova"])).split()) < MIN_PROOF_WORDS:
            check.errors.append(f"{where}: a prova precisa de ao menos {MIN_PROOF_WORDS} palavras copiadas do trecho {segment}")
        else:
            check.errors.append(f"{where}: a prova não está, palavra por palavra, no trecho {segment}")
    if check.segments_valid < check.segments_asked:
        check.errors.append(f"{check.segments_asked - check.segments_valid} trecho(s) fora do pacote")
    return check


def proved_items(answer: object) -> Iterator[tuple[str, dict[str, object]]]:
    """Every part of an answer that must carry a proof, with where it is: the category, the items of each list and the request (diligência)."""
    if not isinstance(answer, dict):
        return
    if isinstance(answer.get("categoria_prova"), dict):
        yield "categoria_prova", answer["categoria_prova"]
    for name in LISTS:
        for index, item in enumerate(answer.get(name) or []):
            if isinstance(item, dict):
                yield f"{name}[{index}]", item
    if isinstance(answer.get("diligencia"), dict):
        yield "diligencia", answer["diligencia"]


def _squeeze(text: str) -> str:
    return " ".join(normalize_for_matching(text).split())


def _validate(value: object, schema: dict[str, object], path: str, errors: list[str]) -> None:
    """The subset of JSON Schema the reading schemas use: object, array, string (enum, const, maxLength, pattern), integer (minimum), anyOf."""
    if "anyOf" in schema:
        if not any(not _errors_of(value, option) for option in schema["anyOf"]):  # type: ignore[union-attr]
            errors.append(f"{path}: nenhuma das formas permitidas")
        return
    kind = schema.get("type")
    if kind == "object":
        if not isinstance(value, dict):
            errors.append(f"{path}: esperado objeto")
            return
        properties = schema.get("properties", {})
        errors.extend(f"{path}.{name}: obrigatório" for name in schema.get("required", []) if name not in value)  # type: ignore[union-attr]
        errors.extend(f"{path}.{name}: não previsto" for name in value if name not in properties)  # type: ignore[operator]
        for name, item in value.items():
            if name in properties:  # type: ignore[operator]
                _validate(item, properties[name], f"{path}.{name}", errors)  # type: ignore[index]
    elif kind == "array":
        if not isinstance(value, list):
            errors.append(f"{path}: esperada lista")
            return
        for index, item in enumerate(value):
            _validate(item, schema["items"], f"{path}[{index}]", errors)  # type: ignore[arg-type]
    elif kind == "string":
        if not isinstance(value, str):
            errors.append(f"{path}: esperado texto")
        elif "enum" in schema and value not in schema["enum"]:  # type: ignore[operator]
            errors.append(f"{path}: valor fora da lista ({value})")
        elif "const" in schema and value != schema["const"]:
            errors.append(f"{path}: esperado {schema['const']}")
        elif len(value) > int(schema.get("maxLength", len(value))):  # type: ignore[arg-type]
            errors.append(f"{path}: longo demais")
    elif kind == "integer" and (not isinstance(value, int) or isinstance(value, bool) or value < int(schema.get("minimum", value))):  # type: ignore[arg-type]
        errors.append(f"{path}: esperado inteiro válido")


def _errors_of(value: object, schema: dict[str, object]) -> list[str]:
    found: list[str] = []
    _validate(value, schema, "", found)
    return found
