"""SEI public search discovery with paginated, resumable checkpoints."""

import logging
from contextlib import closing
from dataclasses import dataclass
from datetime import date

from cade_case_store.case_repository import CaseRepository
from sei_collector.settings import CollectorConfig
from sei_collector.errors import HtmlParseError, SourcePausedError
from sei_collector.portal.http_models import HttpRequest
from cade_case_store.identifiers import format_process_number, normalize_process_number
from cade_case_store.models import DiscoveredCase
from sei_collector.collection.progress import ProgressReporter, record_run_failure
from run_toolkit.run_logger import CollectionSummary
from cade_case_store.run_repository import RunRepository
from sei_collector.errors import RECOVERABLE_ERRORS
from sei_collector.portal.http_client import SeiHttpClient
from sei_collector.portal.page_cache import SeiPageCache
from sei_collector.portal.search_parser import ParsedSearchForm, ParsedSearchResultsPage, parse_search_form, parse_search_results_page
from sei_collector.portal.search_query import build_search_request
from sei_collector.portal.search_windows import SearchWindow, plan_search_windows

LOG = logging.getLogger(__name__)


@dataclass(slots=True)
class _PageCursor:
    first_index: int = 1
    next_url: str = ""
    expected_total: int = 0


class SeiDiscovery:
    """Discovers SEI cases across case-type and date-range windows."""

    def __init__(
        self,
        *,
        config: CollectorConfig,
        search_url: str,
        http_client: SeiHttpClient,
        case_repo: CaseRepository,
        run_repo: RunRepository,
        page_cache: SeiPageCache,
        progress: ProgressReporter,
    ) -> None:
        self._config = config
        self._search_url = search_url
        self._http = http_client
        self._cases = case_repo
        self._runs = run_repo
        self._cache = page_cache
        self._progress = progress
        self._submit_count = 0

    def discover_in_windows(
        self,
        run_id: str,
        start_date: date | None,
        end_date: date | None,
        case_type: str | None,
        summary: CollectionSummary,
        revisit: bool = False,
    ) -> list[DiscoveredCase]:
        try:
            form = self._load_search_form()
            windows = plan_search_windows(
                form,
                requested_type=case_type,
                type_aliases=self._config.sei.case_types,
                start_date=start_date,
                end_date=end_date,
                window_days=self._config.collection.window_days,
            )
        except SourcePausedError:
            raise
        except RECOVERABLE_ERRORS as exc:
            self._record_failure(summary, run_id, "search_form", self._search_url, exc)
            return []

        self._progress.start_discovery(len(windows))
        discovered_by_number: dict[str, DiscoveredCase] = {}
        for index, window in enumerate(windows, start=1):
            try:
                settled = None if revisit else self._settled_cases(window)
                found = settled if settled is not None else self._search_window(run_id, form, window, window_index=index, total_windows=len(windows))
            except SourcePausedError:
                raise
            except RECOVERABLE_ERRORS as exc:
                summary.windows_failed += 1
                self._record_failure(summary, run_id, "search_window", window.key, exc)
                continue
            discovered_by_number.update((item.normalized_number, item) for item in found)
            summary.windows_succeeded += 1
            self._progress.complete_search_window(index, len(windows), window.key, len(found), len(discovered_by_number))
        summary.cases_discovered = len(discovered_by_number)
        return list(discovered_by_number.values())

    def find_case_by_number(self, run_id: str, number: str, *, force_search: bool = False) -> DiscoveredCase:
        normalized = normalize_process_number(number)
        if not force_search:
            existing = self._cases.get_case(normalized)
            if existing is not None:
                return DiscoveredCase(
                    normalized_number=existing.normalized_number,
                    formatted_number=existing.formatted_number,
                    public_url=existing.public_url,
                    sei_type_code=existing.sei_type_code,
                    sei_type_label=existing.sei_type_label,
                )
        formatted = format_process_number(normalized)
        found = self._search_window(run_id, self._load_search_form(), SearchWindow(number=formatted))
        for item in found:
            if item.normalized_number == normalized:
                return item
        raise ValueError(f"Processo não encontrado na pesquisa pública: {formatted}")

    def _record_failure(self, summary: CollectionSummary, run_id: str, stage: str, target: str, exc: Exception) -> None:
        record_run_failure(
            run_repo=self._runs, progress=self._progress, summary=summary,
            run_id=run_id, stage=stage, target=target, exc=exc,
        )

    def _load_search_form(self) -> ParsedSearchForm:
        with closing(self._http.fetch(HttpRequest(self._search_url))) as response:
            body, charset = response.read(), response.charset
        try:
            form = parse_search_form(self._search_url, body, charset)
        except HtmlParseError as exc:
            failed_path = self._cache.save_failed_page("search_form", body)
            raise HtmlParseError(f"{exc} [html={failed_path}]") from exc
        self._cache.save_search_form(body)
        LOG.info("Formulário de pesquisa carregado (%d tipos disponíveis)", len(form.case_types))
        return form

    def _settled_cases(self, window: SearchWindow) -> list[DiscoveredCase] | None:
        """What an earlier run found in a window it finished long after the window's end; None when the window must be searched."""
        if window.end_date is None:
            return None
        settled_run = self._runs.find_settled_window(window.key, window.end_date.isoformat(), self._config.collection.search_window_settled_days)
        if settled_run is None:
            return None
        LOG.info("Janela %s já assentada: reaproveitando o que a execução %s achou", window.key, settled_run)
        return self._runs.list_window_cases(settled_run, window.key)

    def _search_window(
        self,
        run_id: str,
        form: ParsedSearchForm,
        window: SearchWindow,
        *,
        window_index: int = 1,
        total_windows: int = 1,
    ) -> list[DiscoveredCase]:
        checkpoint = self._runs.get_search_checkpoint(run_id, window.key)
        if checkpoint and checkpoint.status in {"empty_confirmed", "completed"}:
            LOG.info("Janela %s já concluída anteriormente (%s)", window.key, checkpoint.status)
            return self._runs.list_window_cases(run_id, window.key)

        cursor = _PageCursor(checkpoint.next_first_index, checkpoint.next_url, checkpoint.expected_total) if checkpoint else _PageCursor()
        seen = {item.normalized_number for item in self._runs.list_window_cases(run_id, window.key)}
        while True:
            page = self._fetch_results_page(run_id, form, window, cursor, seen)
            self._store_page(run_id, window, page, seen)
            if page.cases and page.total > len(seen):
                self._progress.update_search_page(window_index, total_windows, len(seen), page.total)
            cursor = _PageCursor(cursor.first_index + len(page.cases), page.next_url, page.total)
            finished = not page.next_url
            self._save_checkpoint(run_id, window, cursor, len(seen), "in_progress" if not finished else ("completed" if seen else "empty_confirmed"))
            if finished:
                return self._runs.list_window_cases(run_id, window.key)

    def _fetch_results_page(
        self, run_id: str, form: ParsedSearchForm, window: SearchWindow, cursor: _PageCursor, seen: set[str],
    ) -> ParsedSearchResultsPage:
        self._submit_count += 1
        request = build_search_request(
            form, submit_count=self._submit_count, type_code=window.type_code,
            start_date=window.start_date, end_date=window.end_date, number=window.number,
            action_url=cursor.next_url,
        )
        with closing(self._http.fetch(request)) as response:
            body, resp_url, charset = response.read(), response.url, response.charset
        try:
            page = parse_search_results_page(
                resp_url, body, expected_first=cursor.first_index, sei_type_code=window.type_code, charset=charset,
            )
            _require_consistent_page(page, cursor, seen)
            return page
        except HtmlParseError as exc:
            failed_path = self._cache.save_failed_page(f"search_{window.key}", body)
            message = f"{exc} [html={failed_path}]"
            self._save_checkpoint(run_id, window, cursor, len(seen), "failed", last_error=message)
            raise HtmlParseError(message) from exc

    def _store_page(self, run_id: str, window: SearchWindow, page: ParsedSearchResultsPage, seen: set[str]) -> None:
        if not page.cases:
            return
        self._cases.upsert_discovered_cases(list(page.cases))
        numbers = [item.normalized_number for item in page.cases]
        self._runs.record_window_cases(run_id, window.key, numbers)
        seen.update(numbers)

    def _save_checkpoint(
        self, run_id: str, window: SearchWindow, cursor: _PageCursor, discovered: int, status: str, last_error: str = "",
    ) -> None:
        self._runs.save_search_checkpoint(
            run_id=run_id, window_key=window.key, next_first_index=cursor.first_index, next_url=cursor.next_url,
            expected_total=cursor.expected_total, discovered_count=discovered, status=status, last_error=last_error,
        )


def _require_consistent_page(page: ParsedSearchResultsPage, cursor: _PageCursor, seen: set[str]) -> None:
    if cursor.expected_total and page.total != cursor.expected_total:
        raise HtmlParseError("Total de resultados mudou durante a paginação.")
    numbers = [item.normalized_number for item in page.cases]
    if numbers and all(number in seen for number in numbers):
        raise HtmlParseError("Página de processos repetida.")
