"""The JSON Schema of one reading: what a document of this family, issued by this body, read at this level, may say (plan, 3.1 and 5.7.1).

The schema goes to ``claude -p --json-schema``: closed lists are enums, so a value outside them cannot come back. It depends only on
(family, body, level, justification, scope), never on the document, so the calls of one family share it byte for byte and the
cache of the prefix can work (5.2). Proof is a segment number (``trecho_id``), checked against the pack in code (5.4).

Levels (by kind of document, ``nivel_por_tipo.csv``; 5.1):
- ``completo``: acts, assertions, parties, representation and cited processes (technical notes, opinions, votes, decisions);
- ``partes``: parties, representation and the acts a party asks for (petitions, powers of attorney, attendance lists);
- ``atos``: acts and cited processes only (procedural orders, certificates of distribution, publications);
- ``curto``: addressee, subject and deadline (letters, questionnaires);
- ``metadados``: no call at all; category and description come from the kind and the title (e-mails, receipts, plain certificates).
"""

import csv
import hashlib
import json
from functools import cache
from pathlib import Path

from case_timeline_ai_filler.leitura.vocabulario import (CATEGORIES, CITATION_RELATIONS, PARTY_ROLES, QUALIFICATIONS, acts_for, fields_for)

SCHEMA_REVISION = "1"
COMPLETE, PARTIES, ACTS_ONLY, SHORT, METADATA = "completo", "partes", "atos", "curto", "metadados"
LEVELS = (COMPLETE, PARTIES, ACTS_ONLY, SHORT, METADATA)
PARTY_ACTS = ("protocolo", "pedido_prorrogacao_prazo", "pedido_medida_preventiva", "recurso_de_terceiro", "embargos_opostos", "tcc_proposto", "outro")
# AC approved without restrictions by the SG, with the certificate of finality and no appeal, call-up or distribution (5.7.2, item 1): no Tribunal phase.
TRIBUNAL_PHASE_ACTS = ("impugnacao_sg", "distribuicao_relator", "inclusao_em_pauta", "julgamento_tribunal", "acc_celebrado", "avocacao", "recurso_de_terceiro")
TRIBUNAL_PHASE_FIELDS = ("prorrogacao_prazo_ac",)
PREPARATORY_ACTS = ("instauracao_pp",)  # art. 66, § 6: a representation by those bodies opens the IA or PA directly
_DATE = {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"}
_ID = {"type": "integer", "minimum": 1}
_TABLE = Path(__file__).with_name("nivel_por_tipo.csv")


@cache
def levels_by_kind() -> dict[str, str]:
    with _TABLE.open(encoding="utf-8", newline="") as handle:
        rows = {row["tipo_de_documento"]: row["nivel"] for row in csv.DictReader(handle, delimiter=";")}
    wrong = {kind: level for kind, level in rows.items() if level not in LEVELS}
    if wrong:
        raise ValueError(f"{_TABLE.name}: nível desconhecido em {wrong}")
    return rows


def level_of(document_kind: str) -> str:
    """A kind the table does not know is read in full: no pruning without a reason written down."""
    return levels_by_kind().get(document_kind, COMPLETE)


def reading_schema(family: str, body: str, level: str, justification: str = "motivo", *, without_tribunal_phase: bool = False,
                   without_preparatory: bool = False) -> dict[str, object]:
    if level == METADATA:
        raise ValueError("Documento de metadados não vai ao modelo.")
    properties: dict[str, object] = {"categoria": {"type": "string", "enum": list(CATEGORIES)}, "descricao": {"type": "string", "maxLength": 300}}
    acts = [act for act in acts_for(family) if not (without_tribunal_phase and act in TRIBUNAL_PHASE_ACTS) and not (without_preparatory and act in PREPARATORY_ACTS)]
    if level == SHORT:
        properties["diligencia"] = _object({"destinatario": {"type": "string"}, "assunto": {"type": "string", "maxLength": 300},
                                            "prazo_dias": {"type": "integer", "minimum": 0}, "trecho_id": _ID}, required=("destinatario", "assunto", "trecho_id"))
    if level in (COMPLETE, ACTS_ONLY, PARTIES):
        allowed = acts if level != PARTIES else [act for act in acts if act in PARTY_ACTS]
        properties["atos"] = _array(_object({"ato": {"type": "string", "enum": allowed}, "data": _DATE, "orgao": {"type": "string"}, "trecho_id": _ID},
                                            required=("ato", "trecho_id")))
    if level == COMPLETE:
        fields = {name: values for name, values in fields_for(family, body).items() if not (without_tribunal_phase and name in TRIBUNAL_PHASE_FIELDS)}
        properties["afirmacoes"] = _array({"anyOf": [_assertion(name, values) for name, values in fields.items()]}) if fields else _array(_object({}))
    if level in (COMPLETE, PARTIES):
        properties["partes"] = _array(_object({"nome": {"type": "string"}, "papel": {"type": "string", "enum": list(PARTY_ROLES)}, "cnpj": {"type": "string"},
                                               "habilitacao": {"type": "string", "enum": list(QUALIFICATIONS)}, "trecho_id": _ID}, required=("nome", "papel", "trecho_id")))
        properties["representacao"] = _array(_object({key: {"type": "string"} for key in ("parte", "escritorio", "advogado", "oab", "consultoria", "consultor")}
                                                     | {"trecho_id": _ID}, required=("trecho_id",)))
    if level in (COMPLETE, ACTS_ONLY):
        properties["processos_citados"] = _array(_object({"numero": {"type": "string"}, "relacao": {"type": "string", "enum": list(CITATION_RELATIONS)},
                                                          "trecho_id": _ID}, required=("numero", "relacao", "trecho_id")))
    if justification == "motivo":
        properties["motivo"] = {"type": "string", "maxLength": 200}  # up to about 25 words; the pilot decides whether it stays (5.4)
    return _object(properties, required=("categoria", "descricao"))


_UNSUPPORTED = ("maxLength", "minLength", "minimum", "maximum")  # refused by structured outputs (400); checked in code instead (conferencia.py)


def sendable_schema(schema: object) -> object:
    """The schema as sent with the call: the constraints structured outputs do not accept move to the description, as the SDK helpers do."""
    if isinstance(schema, list):
        return [sendable_schema(item) for item in schema]
    if not isinstance(schema, dict):
        return schema
    kept = {key: sendable_schema(value) for key, value in schema.items() if key not in _UNSUPPORTED}
    notes = [f"{key}: {schema[key]}" for key in _UNSUPPORTED if key in schema]
    if notes:
        kept["description"] = "; ".join(filter(None, [str(schema.get("description", "")), *notes]))
    return kept


def schema_version(family: str, body: str, level: str, justification: str, *, without_tribunal_phase: bool = False, without_preparatory: bool = False) -> str:
    """Readable and exact: the parts that chose the schema, and a short hash of the schema itself (a change of the lists changes it)."""
    schema = reading_schema(family, body, level, justification, without_tribunal_phase=without_tribunal_phase, without_preparatory=without_preparatory)
    digest = hashlib.sha256(json.dumps(schema, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:8]
    scope = "".join(flag for flag, on in (("-sem_tribunal", without_tribunal_phase), ("-sem_pp", without_preparatory)) if on)
    return f"{family}.{body}.{level}{scope}.{justification}/{SCHEMA_REVISION}.{digest}"


def _assertion(name: str, values: tuple[str, ...] | None) -> dict[str, object]:
    value: dict[str, object] = {"type": "string", "enum": list(values)} if values else {"type": "string", "maxLength": 300}
    return _object({"campo": {"type": "string", "const": name}, "valor": value, "trecho_id": _ID}, required=("campo", "valor", "trecho_id"))


def _object(properties: dict[str, object], required: tuple[str, ...] = ()) -> dict[str, object]:
    return {"type": "object", "properties": properties, "required": list(required), "additionalProperties": False}


def _array(items: dict[str, object]) -> dict[str, object]:
    return {"type": "array", "items": items}
