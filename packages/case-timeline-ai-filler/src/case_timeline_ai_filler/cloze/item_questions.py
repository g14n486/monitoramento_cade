"""Each question about items: the question that asks and checks, and the finder of the items it asks about. Exported only when named."""

import sqlite3
from collections.abc import Callable

from case_timeline_ai_filler.cloze.blanks import ClozeQuestion
from case_timeline_ai_filler.cloze.item_packs import ItemToAsk
from case_timeline_ai_filler.cloze.item_variables import CNAE_OWNER_VARIABLE, CONSULTANCY_ROLE_VARIABLE, LAW_FIRM_SIGNATURE_VARIABLE
from case_timeline_ai_filler.cloze.questions.cnae_owner import CnaeOwnerQuestion, unowned_cnaes
from case_timeline_ai_filler.cloze.questions.consultancy_role import ConsultancyRoleQuestion, weak_consultancy_mentions
from case_timeline_ai_filler.cloze.questions.law_firm_signature import LawFirmSignatureQuestion, unowned_oabs
from case_timeline_builder.domain.dictionaries import Dictionaries

ItemFinder = Callable[[sqlite3.Connection, Dictionaries, str], list[ItemToAsk]]

ITEM_QUESTIONS: dict[str, tuple[ClozeQuestion, ItemFinder]] = {
    CNAE_OWNER_VARIABLE: (CnaeOwnerQuestion(), unowned_cnaes),
    CONSULTANCY_ROLE_VARIABLE: (ConsultancyRoleQuestion(), lambda connection, dictionaries, number: weak_consultancy_mentions(connection, number)),
    LAW_FIRM_SIGNATURE_VARIABLE: (LawFirmSignatureQuestion(), unowned_oabs),
}
