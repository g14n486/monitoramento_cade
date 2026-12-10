"""Each question about items: the question that asks and checks, and the finder of the items it asks about. Exported only when named."""

import sqlite3
from collections.abc import Callable

from case_timeline_ai_filler.cloze.blanks import ClozeQuestion
from case_timeline_ai_filler.cloze.item_packs import ItemToAsk
from case_timeline_ai_filler.cloze.item_variables import (CNAE_OWNER_VARIABLE, CONSULTANCY_ROLE_VARIABLE, DICTIONARY_TERM_VARIABLE,
                                                          LAW_FIRM_SIGNATURE_VARIABLE)
from case_timeline_ai_filler.cloze.questions.cnae_owner import CnaeOwnerQuestion, unowned_cnaes
from case_timeline_ai_filler.cloze.questions.dictionary_term import DictionaryTermQuestion, dictionary_term_items
from case_timeline_ai_filler.cloze.questions.consultancy_role import ConsultancyRoleQuestion, weak_consultancy_mentions
from case_timeline_ai_filler.cloze.questions.law_firm_signature import LawFirmSignatureQuestion, unowned_oabs
from case_timeline_builder.domain.dictionaries import Dictionaries
from case_timeline_builder.extraction.case_documents import TextReader

# (connection, dictionaries, case number or "" for all, text reader): most finders read only the database.
ItemFinder = Callable[[sqlite3.Connection, Dictionaries, str, TextReader], list[ItemToAsk]]

ITEM_QUESTIONS: dict[str, tuple[ClozeQuestion, ItemFinder]] = {
    CNAE_OWNER_VARIABLE: (CnaeOwnerQuestion(), lambda connection, dictionaries, number, _: unowned_cnaes(connection, dictionaries, number)),
    CONSULTANCY_ROLE_VARIABLE: (ConsultancyRoleQuestion(), lambda connection, _, number, __: weak_consultancy_mentions(connection, number)),
    LAW_FIRM_SIGNATURE_VARIABLE: (LawFirmSignatureQuestion(), lambda connection, dictionaries, number, _: unowned_oabs(connection, dictionaries, number)),
    DICTIONARY_TERM_VARIABLE: (DictionaryTermQuestion(), dictionary_term_items),
}
