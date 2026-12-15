from case_timeline_builder.domain.trigger import Trigger
from case_timeline_builder.triggers.case_type import CASE_TYPE_TRIGGERS
from case_timeline_builder.triggers.documents import DOCUMENT_TITLE_TRIGGERS
from case_timeline_builder.triggers.filings_and_access import FILINGS_AND_ACCESS_TRIGGERS
from case_timeline_builder.triggers.life_of_the_case import LIFE_OF_THE_CASE_TRIGGERS

ALL_TRIGGERS: tuple[Trigger, ...] = CASE_TYPE_TRIGGERS + DOCUMENT_TITLE_TRIGGERS + LIFE_OF_THE_CASE_TRIGGERS + FILINGS_AND_ACCESS_TRIGGERS
