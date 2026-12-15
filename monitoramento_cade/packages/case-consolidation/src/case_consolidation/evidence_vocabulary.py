"""The builder's words the consolidation reads: event types a document can prove, strongest first, and who decides.

The consolidation reads the builder's tables and never its code, so these names are copied here.
``tests/test_vocabulary_between_packages.py`` compares them with the builder's, so a word changed there and not here fails a test.
"""

RITE_EVENT_TYPES = ("rito_convertido", "rito_adotado", "rito_pedido")  # a conversion beats an adoption, which beats a request
COMPLEXITY_EVENT_TYPES = ("complexidade_declarada",)
DECIDER_OF_EVENT = {"decisao_superintendencia_geral": "superintendencia_geral", "decisao_tribunal": "tribunal"}
SG_INSTRUCTION_CLOSED = "encerramento"  # the SG closes its instruction and sends the case to the Tribunal: the case goes on
DATE_OF_COLLECTION = "coleta"  # an event dated the day it was collected (the cadastral type), not a moment in the life of the case
DEE_UNIT = "DEE"
# The collector's word (English, durable data) for a movement that only moves the process between units.
UNIT_TRANSFER = "unit_transfer"
# The consolidation's own event: the registration of the principal process, read from the portal's header.
REGISTRATION = "autuacao"
CASE_HEADER = "cabecalho_do_caso"  # the builder's source kind for what the portal's header says


def sql_list(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{value}'" for value in values)
