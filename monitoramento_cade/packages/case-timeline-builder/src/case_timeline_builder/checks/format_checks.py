"""Checks of a value's own format, against a rule that does not depend on the passage: the same kind of note as the context checks.

- a cited process number whose check digits do not follow the NUP rule: misspelled in the document, or from another numbering;
- a CNAE the official table of subclasses (``dict/cnae_subclasses.csv``) does not list: misspelled, or from an older CNAE version;
- without that table, a CNAE whose division (first two digits) belongs to no section of ``dict/setores_cnae.csv``.
"""

from cade_case_store.identifiers import has_valid_check_digits, process_check_digits
from case_timeline_builder.checks.context_checks import ALERT, ITEM_OBSERVATION, ContextCheck
from case_timeline_builder.domain.dictionaries import Dictionaries
from case_timeline_builder.extraction.values.observations import Observation

CHECK_DIGIT = "formato.digito_verificador"
CNAE_DIVISION = "formato.cnae_divisao_inexistente"
CNAE_UNKNOWN = "formato.cnae_inexistente"


def check_formats(observations: tuple[Observation, ...], dictionaries: Dictionaries) -> tuple[ContextCheck, ...]:
    found = [_alert(o, CHECK_DIGIT, f"pela regra do NUP, os dígitos seriam {process_check_digits(o.value)} (número mal escrito ou de outra numeração)")
             for o in observations if o.kind == "processo_citado" and not has_valid_check_digits(o.value)]
    if dictionaries.cnae_subclasses:  # the official table settles it, the division included
        found += [_alert(o, CNAE_UNKNOWN, f"{o.value} não está na tabela oficial de subclasses da CNAE (código mal escrito ou de versão anterior da CNAE)")
                  for o in observations if o.kind == "cnae" and o.value not in dictionaries.cnae_subclasses]
    elif dictionaries.sectors:  # without the sections, no division can be told apart from a missing one
        found += [_alert(o, CNAE_DIVISION, f"a divisão {o.value[:2]} não pertence a nenhuma seção da CNAE")
                  for o in observations if o.kind == "cnae" and dictionaries.sector_of(o.value) is None]
    return tuple(found)


def _alert(observation: Observation, check_id: str, detail: str) -> ContextCheck:
    return ContextCheck(ITEM_OBSERVATION, observation.item_key, observation.source_ref, observation.page, check_id, ALERT, detail)
