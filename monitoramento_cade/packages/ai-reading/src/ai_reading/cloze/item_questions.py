"""Each question about items: the question that asks and checks, and the finder of the items it asks about. Exported only when named."""

import sqlite3
from collections.abc import Callable

from ai_reading.cloze.blanks import ClozeQuestion
from ai_reading.cloze.item_packs import ItemToAsk
from ai_reading.cloze.item_variables import (CNAE_OWNER_VARIABLE, CONSULTANCY_ROLE_VARIABLE, DICTIONARY_TERM_VARIABLE,
                                                          LAW_FIRM_SIGNATURE_VARIABLE)
from ai_reading.cloze.questions.cnae_owner import CnaeOwnerQuestion, unowned_cnaes
from ai_reading.cloze.questions.dictionary_term import DictionaryTermQuestion, dictionary_term_items
from ai_reading.cloze.questions.consultancy_role import ConsultancyRoleQuestion, weak_consultancy_mentions
from ai_reading.cloze.questions.law_firm_signature import LawFirmSignatureQuestion, unowned_oabs
from dictionaries.dictionaries import Dictionaries
from document_text.document_text import TextReader

# (connection, dictionaries, case number or "" for all, text reader): most finders read only the database.
ItemFinder = Callable[[sqlite3.Connection, Dictionaries, str, TextReader], list[ItemToAsk]]

ITEM_QUESTIONS: dict[str, tuple[ClozeQuestion, ItemFinder]] = {
    CNAE_OWNER_VARIABLE: (CnaeOwnerQuestion(), lambda connection, dictionaries, number, _: unowned_cnaes(connection, dictionaries, number)),
    CONSULTANCY_ROLE_VARIABLE: (ConsultancyRoleQuestion(), lambda connection, _, number, __: weak_consultancy_mentions(connection, number)),
    LAW_FIRM_SIGNATURE_VARIABLE: (LawFirmSignatureQuestion(), lambda connection, dictionaries, number, _: unowned_oabs(connection, dictionaries, number)),
    DICTIONARY_TERM_VARIABLE: (DictionaryTermQuestion(), dictionary_term_items),
}
