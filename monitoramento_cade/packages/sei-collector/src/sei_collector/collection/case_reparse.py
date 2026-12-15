"""Re-reading the case pages already on disk, so parser fixes reach the database without the network."""

import hashlib
import logging
from dataclasses import dataclass, field

from cade_case_store.case_repository import CaseRepository
from sei_collector.errors import HtmlParseError
from cade_case_store.models import StoredCase
from sei_collector.portal.case_page_parser import parse_case_page
from sei_collector.portal.page_cache import SeiPageCache

LOG = logging.getLogger(__name__)


@dataclass(slots=True)
class ReparseSummary:
    cases_reparsed: int = 0
    cases_without_cache: int = 0
    cases_failed: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "cases_reparsed": self.cases_reparsed,
            "cases_without_cache": self.cases_without_cache,
            "cases_failed": self.cases_failed,
        }


def reparse_cached_cases(case_repo: CaseRepository, page_cache: SeiPageCache, normalized_number: str = "") -> ReparseSummary:
    """Parse the cached page of every collected case (or of one) and store the result; never fetches."""
    summary = ReparseSummary()
    filters = {"normalized_number": normalized_number} if normalized_number else {}
    for case in case_repo.query_cases(**filters):
        if case.is_case_page_collected:
            _reparse_one(case, case_repo, page_cache, summary)
    return summary


def _reparse_one(case: StoredCase, case_repo: CaseRepository, page_cache: SeiPageCache, summary: ReparseSummary) -> None:
    path = page_cache.case_page_path(case.normalized_number)
    if not path.is_file():
        summary.cases_without_cache += 1
        LOG.warning("Sem página em cache para %s; use collect para baixá-la", case.formatted_number)
        return
    body = path.read_bytes()
    try:
        parsed = parse_case_page(case.public_url, body, case.normalized_number)
    except HtmlParseError as exc:
        summary.cases_failed.append(case.formatted_number)
        LOG.error("Página em cache de %s não pôde ser relida: %s", case.formatted_number, exc)
        return
    case_repo.save_case_page(parsed, hashlib.sha256(body).hexdigest(), case.case_page_cache_path, case.case_page_captured_at)
    summary.cases_reparsed += 1
