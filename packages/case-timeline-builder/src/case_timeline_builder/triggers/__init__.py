from ..trigger import Trigger
from .case_type import CASE_TYPE_TRIGGERS
from .documents import DOCUMENT_TITLE_TRIGGERS
from .filings_and_access import FILINGS_AND_ACCESS_TRIGGERS
from .life_of_the_case import LIFE_OF_THE_CASE_TRIGGERS

ALL_TRIGGERS: tuple[Trigger, ...] = CASE_TYPE_TRIGGERS + DOCUMENT_TITLE_TRIGGERS + LIFE_OF_THE_CASE_TRIGGERS + FILINGS_AND_ACCESS_TRIGGERS
