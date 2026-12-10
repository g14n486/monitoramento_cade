"""The event types of the builder's table that a document can prove, strongest first.

The consolidation reads the builder's tables and never its code, so these names are copied here; ``tests/test_consolidation.py``
compares them with the builder's evidence tiers, so a type added there and forgotten here fails a test instead of vanishing from the base.
"""

RITE_EVENT_TYPES = ("rito_convertido", "rito_adotado", "rito_pedido")  # a conversion beats an adoption, which beats a request
COMPLEXITY_EVENT_TYPES = ("complexidade_declarada",)


def sql_list(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{value}'" for value in values)
