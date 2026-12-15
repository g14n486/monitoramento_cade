"""Fetching, caching, and storing the public case page (autuação, protocols, movements)."""

import logging
from contextlib import closing
from urllib.error import HTTPError

from cade_case_store.case_repository import CaseRepository
from sei_collector.settings import CollectorConfig
from sei_collector.errors import CasePageMismatchError, HtmlParseError, SourcePausedError
from sei_collector.portal.http_models import HttpRequest
from cade_case_store.models import DiscoveredCase, ParsedCasePage, StoredCase
from run_toolkit.run_logger import CollectionSummary
from sei_collector.portal.case_page_parser import parse_case_page
from sei_collector.collection.discovery import SeiDiscovery
from sei_collector.portal.http_client import SeiHttpClient
from sei_collector.portal.page_cache import SeiPageCache

LOG = logging.getLogger(__name__)
_GONE_STATUS_CODES = {404, 410}
_SECONDS_PER_DAY = 86_400


class CasePageCollector:
    """Returns the stored case for a discovered one, reading the portal only when the cache is stale."""

    def __init__(
        self,
        *,
        config: CollectorConfig,
        http_client: SeiHttpClient,
        case_repo: CaseRepository,
        page_cache: SeiPageCache,
        discovery: SeiDiscovery,
    ) -> None:
        self._config = config
        self._http = http_client
        self._cases = case_repo
        self._cache = page_cache
        self._discovery = discovery

    def obtain(self, run_id: str, case: DiscoveredCase, revisit: bool, summary: CollectionSummary) -> StoredCase:
        max_age = 0.0 if revisit else float(self._config.collection.case_page_refresh_days * _SECONDS_PER_DAY)
        existing = self._cases.get_case(case.normalized_number)
        has_fresh_cache = self._cache.load_fresh_case_page(case.normalized_number, max_age) is not None
        if has_fresh_cache and existing is not None and existing.is_case_page_collected:
            summary.case_pages_reused += 1
            LOG.info("Página do caso %s reutilizada do cache", case.formatted_number)
            return existing

        parsed, body = self._fetch_and_parse(run_id, case)
        cache_info = self._cache.save_case_page(case.normalized_number, body)
        self._cases.save_case_page(parsed, cache_info.sha256, cache_info.relative_path, cache_info.captured_at)
        summary.case_pages_collected += 1
        LOG.info(
            "Página do caso %s coletada (interessados=%d, protocolos=%d, andamentos=%d, status=%s)",
            parsed.formatted_number, len(parsed.interested_parties), len(parsed.protocols),
            len(parsed.movements), parsed.case_status,
        )
        stored = self._cases.get_case(case.normalized_number)
        if stored is None:
            raise RuntimeError(f"Processo recém-gravado ausente da base: {case.formatted_number}")
        return stored

    def _fetch_and_parse(self, run_id: str, case: DiscoveredCase) -> tuple[ParsedCasePage, bytes]:
        try:
            return self._download_and_parse(case.normalized_number, case.public_url)
        except SourcePausedError:
            raise
        except HTTPError as exc:
            exc.close()
            if exc.code not in _GONE_STATUS_CODES:
                raise
        except CasePageMismatchError:
            pass

        LOG.warning("Link do processo %s expirou; buscando um novo na pesquisa pública", case.formatted_number)
        refreshed = self._discovery.find_case_by_number(run_id, case.formatted_number, force_search=True)
        if refreshed.public_url == case.public_url:
            raise CasePageMismatchError("O SEI ainda apresenta um link inválido para o processo.")
        return self._download_and_parse(refreshed.normalized_number, refreshed.public_url)

    def _download_and_parse(self, normalized_number: str, url: str) -> tuple[ParsedCasePage, bytes]:
        with closing(self._http.fetch(HttpRequest(url))) as response:
            body, resp_url, charset = response.read(), response.url, response.charset
        try:
            parsed = parse_case_page(resp_url, body, normalized_number, charset)
        except HtmlParseError as exc:
            failed_path = self._cache.save_failed_page(f"case_{normalized_number}", body)
            raise HtmlParseError(f"{exc} [html={failed_path}]") from exc
        return parsed, body
