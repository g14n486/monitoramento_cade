"""Loads the text rules from the two CSV files beside this module, checking each rule against its own samples.

``sinais_de_texto.csv``: one rule per row (what event it proves, in which document kinds, the phrase, the value).
``amostras_de_sinais.csv``: one sample per row (``real`` from a collected case, ``sintetica`` written by hand, or
``negativa``: a passage the rule must not match). A real sample that the rule does not match, or a negative it does,
stops the load naming file and line: the catalogue can only hold rules that still do what their samples say.
"""

import re
from pathlib import Path

from case_timeline_builder.domain.case_profiles import PROFILES
from case_timeline_builder.domain.editable_tables import EditableTableError, cell_values, read_rows, require
from case_timeline_builder.domain.event_vocabulary import OUTCOMES_OF_EVENT, RITE_STAGES, TEXT_RULE_ATTRIBUTES, TEXT_RULE_EVENT_TYPES
from case_timeline_builder.events.text_rule import TextEventRule
from text_tools.text_matching import normalize_for_matching

RULE_COLUMNS = ("regra", "evento", "atributo", "perfis", "rito_vigente", "tipos_de_documento", "padrao", "grupo_do_valor", "valor", "valor_anterior", "premissas", "justificativa")
SAMPLE_COLUMNS = ("regra", "tipo", "texto")
REAL, SYNTHETIC, NEGATIVE = "real", "sintetica", "negativa"
EVERY_PROFILE = "todos"
ANY_RITE = "qualquer"


def load_text_rules(rules_file: Path, samples_file: Path) -> tuple[TextEventRule, ...]:
    rules = _read_rules(rules_file)
    samples = _read_samples(samples_file, rules)
    return tuple(TextEventRule(**fields, real_samples=samples[rule_id][REAL], synthetic_positives=samples[rule_id][SYNTHETIC],
                               negatives=samples[rule_id][NEGATIVE]) for rule_id, fields in rules.items())


def _read_rules(path: Path) -> dict[str, dict]:
    rules: dict[str, dict] = {}
    for line, row in read_rows(path, RULE_COLUMNS):
        rule_id = row["regra"].strip()
        require(rule_id, path, line, "informe o nome da regra")
        require(rule_id not in rules, path, line, f"a regra '{rule_id}' aparece mais de uma vez")
        rules[rule_id] = _rule_fields(path, line, rule_id, row)
    return rules


def _rule_fields(path: Path, line: int, rule_id: str, row: dict[str, str]) -> dict:
    event_type, attribute, group, value = row["evento"].strip(), row["atributo"].strip(), row["grupo_do_valor"].strip(), row["valor"].strip()
    require(event_type in TEXT_RULE_EVENT_TYPES, path, line, f"evento '{event_type}' desconhecido (use um de: {', '.join(TEXT_RULE_EVENT_TYPES)})")
    require(attribute in TEXT_RULE_ATTRIBUTES, path, line, f"atributo '{attribute}' desconhecido (use um de: {', '.join(a or 'vazio' for a in TEXT_RULE_ATTRIBUTES)})")
    profiles = _profiles(path, line, row["perfis"])
    rite_stages = _rite_stages(path, line, row["rito_vigente"])
    document_kinds = cell_values(row["tipos_de_documento"])
    require(document_kinds, path, line, "informe os tipos_de_documento em que a regra lê (a busca fica restrita a eles)")
    pattern = _compiled(path, line, row["padrao"])
    require(not group or group in pattern.groupindex, path, line, f"o padrão não tem o grupo '{group}' indicado em grupo_do_valor")
    require(group or value or not attribute, path, line, "informe o valor que a regra dá ou o grupo do padrão de onde ele sai")
    _require_a_listed_outcome(path, line, event_type, group, value)
    return {"rule_id": rule_id, "event_type": event_type, "attribute": attribute, "profiles": profiles, "rite_stages": rite_stages, "document_kinds": document_kinds, "pattern": pattern,
            "rationale": row["justificativa"].strip(), "to_group": group, "to_value": value, "from_value": row["valor_anterior"].strip(),
            "premises": cell_values(row["premissas"])}


def _require_a_listed_outcome(path: Path, line: int, event_type: str, group: str, value: str) -> None:
    """A decision gives one of the closed outcomes as a literal value: a captured word could be anything."""
    if event_type not in OUTCOMES_OF_EVENT:
        return
    allowed = OUTCOMES_OF_EVENT[event_type]
    require(not group and value in allowed, path, line, f"resultado '{value or group}' fora da lista de {event_type} (use um de: {', '.join(allowed)})")


def _profiles(path: Path, line: int, cell: str) -> tuple[str, ...]:
    """The case profiles a rule reads; ``todos`` is every profile, including ones added later."""
    named = cell_values(cell)
    require(named, path, line, f"informe os perfis de caso em que a regra vale ({', '.join(PROFILES)} ou {EVERY_PROFILE})")
    if named == (EVERY_PROFILE,):
        return tuple(PROFILES)
    for profile in named:
        require(profile in PROFILES, path, line, f"perfil '{profile}' desconhecido (use {', '.join(PROFILES)} ou {EVERY_PROFILE})")
    return named


def _rite_stages(path: Path, line: int, cell: str) -> tuple[str, ...]:
    """The stages of the AC in which a rule reads; ``qualquer`` is every stage (and every rule of a case without rite)."""
    named = cell_values(cell)
    require(named, path, line, f"informe o rito_vigente em que a regra lê ({', '.join(RITE_STAGES)} ou {ANY_RITE})")
    if named == (ANY_RITE,):
        return RITE_STAGES
    for stage in named:
        require(stage in RITE_STAGES, path, line, f"rito vigente '{stage}' desconhecido (use {', '.join(RITE_STAGES)} ou {ANY_RITE})")
    return named


def _compiled(path: Path, line: int, regex: str) -> re.Pattern[str]:
    require(regex.strip(), path, line, "informe o padrão")
    try:
        return re.compile(regex.strip())
    except re.error as error:
        raise EditableTableError(f"{path.name}, linha {line}: o padrão não é uma expressão regular válida ({error})") from error


def _read_samples(path: Path, rules: dict[str, dict]) -> dict[str, dict[str, tuple[str, ...]]]:
    samples: dict[str, dict[str, list[str]]] = {rule_id: {REAL: [], SYNTHETIC: [], NEGATIVE: []} for rule_id in rules}
    for line, row in read_rows(path, SAMPLE_COLUMNS):
        rule_id, kind, text = row["regra"].strip(), row["tipo"].strip(), row["texto"].strip()
        require(rule_id in rules, path, line, f"a regra '{rule_id}' não existe em sinais_de_texto.csv")
        require(kind in (REAL, SYNTHETIC, NEGATIVE), path, line, f"tipo '{kind}' desconhecido (use {REAL}, {SYNTHETIC} ou {NEGATIVE})")
        require(text, path, line, "informe o texto da amostra")
        _require_sample_behaves(path, line, rules[rule_id], kind, text)
        samples[rule_id][kind].append(text)
    return {rule_id: {kind: tuple(texts) for kind, texts in by_kind.items()} for rule_id, by_kind in samples.items()}


def _require_sample_behaves(path: Path, line: int, fields: dict, kind: str, text: str) -> None:
    matches = fields["pattern"].search(normalize_for_matching(text)) is not None
    if kind == NEGATIVE:
        require(not matches, path, line, f"a amostra negativa casa com a regra '{fields['rule_id']}'")
    else:
        require(matches, path, line, f"a regra '{fields['rule_id']}' não casa com a amostra {kind}")
