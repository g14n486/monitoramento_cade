"""The builder's words the consolidation reads: event types a document can prove, strongest first, and who decides.

The consolidation reads the builder's tables and never its code, so these names are copied here.
``tests/test_vocabulary_between_packages.py`` compares them with the builder's, so a word changed there and not here fails a test.
"""

RITE_EVENT_TYPES = ("rito_convertido", "rito_adotado", "rito_pedido")  # a conversion beats an adoption, which beats a request
COMPLEXITY_EVENT_TYPES = ("complexidade_declarada",)
DECIDER_OF_EVENT = {"decisao_superintendencia_geral": "superintendencia_geral", "decisao_tribunal": "tribunal"}


def sql_list(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{value}'" for value in values)
