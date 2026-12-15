"""The text rules of the builder: the catalogue in ``sinais_de_texto.csv`` and ``amostras_de_sinais.csv``, beside this module.

The CSVs are code (versioned, part of the logic fingerprint), kept as tables so a person who knows the cases can
read and propose a rule without reading Python. They load once, at import, and a broken row stops the import.
"""

from importlib.resources import files

from case_timeline_builder.events.text_rule import TextEventRule
from case_timeline_builder.events.text_rule_catalog import load_text_rules

_CATALOGUE = files(__package__)
TEXT_EVENT_RULES: tuple[TextEventRule, ...] = load_text_rules(_CATALOGUE / "sinais_de_texto.csv", _CATALOGUE / "amostras_de_sinais.csv")

RULE_DOCUMENT_KINDS = frozenset(kind for rule in TEXT_EVENT_RULES for kind in rule.document_kinds)
