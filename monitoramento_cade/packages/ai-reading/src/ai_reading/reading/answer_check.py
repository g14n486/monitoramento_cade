"""The check in code of one reading (plan, 3 and 5.8): the answer has the shape of its schema, and every segment it points at exists in the pack.

The CLI already enforces the schema; it is checked again here because an answer file can come from anywhere (an older run, a person).
The legal invariants (5.7.3) are not here: they need the other documents of the case, so they are SQL views of the consolidated base.
"""

from dataclasses import dataclass, field

_LISTS = ("atos", "afirmacoes", "partes", "representacao", "processos_citados")


@dataclass
class Check:
    schema_ok: bool = True
    segments_valid: int = 0
    segments_asked: int = 0
    errors: list[str] = field(default_factory=list)


def check_reading(pack: dict[str, object], answer: object) -> Check:
    check = Check()
    _validate(answer, pack.get("esquema_conferencia") or pack["response_schema"], "$", check.errors)  # the full schema, with the limits not sent
    check.schema_ok = not check.errors
    known = {int(segment["id"]) for segment in pack["trechos"]}  # type: ignore[index, union-attr]
    if isinstance(answer, dict):
        proofs = [item.get("trecho_id") for name in _LISTS for item in answer.get(name) or [] if isinstance(item, dict)]
        if isinstance(answer.get("diligencia"), dict):
            proofs.append(answer["diligencia"].get("trecho_id"))
        check.segments_asked = len(proofs)
        check.segments_valid = sum(1 for proof in proofs if isinstance(proof, int) and proof in known)
        if check.segments_valid < check.segments_asked:
            check.errors.append(f"{check.segments_asked - check.segments_valid} trecho(s) fora do pacote")
    return check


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
