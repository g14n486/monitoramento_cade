"""Orchestrates one SEI collection run: discover cases, read case pages, download documents."""

import logging
from datetime import date

from cade_case_store.case_repository import CaseRepository
from sei_collector.settings import CollectorConfig
from cade_case_store.models import DiscoveredCase
from sei_collector.errors import SourcePausedError
from sei_collector.collection.progress import ProgressReporter, record_run_failure
from run_toolkit.run_logger import CollectionSummary
from cade_case_store.run_repository import RunRepository
from sei_collector.collection.case_collection import CasePageCollector
from sei_collector.collection.discovery import SeiDiscovery
from sei_collector.collection.document_scope import DocumentScope
from sei_collector.collection.document_collection import DocumentCollector
from sei_collector.collection.document_storage import SeiDocumentStore
from sei_collector.errors import RECOVERABLE_ERRORS
from sei_collector.portal.http_client import SeiHttpClient
from sei_collector.portal.page_cache import SeiPageCache

LOG = logging.getLogger(__name__)


class SeiCollector:
    """Runs discovery, then reads each case page and (optionally) its public documents."""

    def __init__(
        self,
        *,
        config: CollectorConfig,
        search_url: str,
        http_client: SeiHttpClient,
        case_repo: CaseRepository,
        run_repo: RunRepository,
        page_cache: SeiPageCache,
        document_store: SeiDocumentStore,
        document_scope: DocumentScope,
        progress: ProgressReporter,
    ) -> None:
        self._config = config
        self._document_scope = document_scope
        self._http = http_client
        self._cases = case_repo
        self._runs = run_repo
        self._progress = progress
        self._discovery = SeiDiscovery(
            config=config, search_url=search_url, http_client=http_client, case_repo=case_repo,
            run_repo=run_repo, page_cache=page_cache, progress=progress,
        )
        self._case_pages = CasePageCollector(
            config=config, http_client=http_client, case_repo=case_repo, page_cache=page_cache, discovery=self._discovery,
        )
        self._documents = DocumentCollector(
            config=config, http_client=http_client, case_repo=case_repo, run_repo=run_repo,
            document_store=document_store, document_scope=document_scope, progress=progress,
        )

    def run(
        self,
        *,
        run_id: str,
        command_name: str,
        download_documents: bool,
        case_number: str | None,
        start_date: date | None,
        end_date: date | None,
        case_type: str | None,
        revisit: bool,
        pending: bool = False,
    ) -> tuple[CollectionSummary, bool]:
        """Run to completion; returns the summary and whether the source paused the run."""
        summary = CollectionSummary(run_id=run_id, command_name=command_name)
        paused_by_source = False
        try:
            targets = (
                self._pending_targets(download_documents, case_type)
                if pending
                else self._resolve_targets(run_id, case_number, start_date, end_date, case_type, summary, revisit)
            )
            self._progress.start_cases(len(targets), download_documents=download_documents)
            for case_index, target in enumerate(targets, start=1):
                self._process_case(run_id, target, case_index, len(targets), download_documents, revisit, summary)
                self._progress.complete_case(
                    case_index, len(targets), target.formatted_number, summary, download_documents=download_documents,
                )
        except SourcePausedError as exc:
            paused_by_source = True
            record_run_failure(
                run_repo=self._runs, progress=self._progress, summary=summary,
                run_id=run_id, stage="source", target=self._http.host, exc=exc,
            )
            LOG.warning("Coleta pausada pela fonte (%s): %s", type(exc).__name__, exc)
        finally:
            self._progress.finish()
            summary.traffic = self._http.traffic.run_totals()
        summary.total_cases_in_db = self._cases.count_cases()
        return summary, paused_by_source

    def _pending_targets(self, download_documents: bool, case_type: str | None) -> list[DiscoveredCase]:
        resolved_type = self._config.sei.case_types.get(case_type or "", case_type or "")
        return self._cases.list_pending(
            download_documents=download_documents, case_type=resolved_type, wanted_document_type=self._document_scope.includes,
        )

    def _resolve_targets(
        self,
        run_id: str,
        case_number: str | None,
        start_date: date | None,
        end_date: date | None,
        case_type: str | None,
        summary: CollectionSummary,
        revisit: bool = False,
    ) -> list[DiscoveredCase]:
        if not case_number:
            return self._discovery.discover_in_windows(run_id, start_date, end_date, case_type, summary, revisit)
        try:
            found = self._discovery.find_case_by_number(run_id, case_number)
        except SourcePausedError:
            raise
        except RECOVERABLE_ERRORS as exc:
            record_run_failure(
                run_repo=self._runs, progress=self._progress, summary=summary,
                run_id=run_id, stage="case_lookup", target=case_number, exc=exc,
            )
            return []
        summary.cases_discovered = 1
        return [found]

    def _process_case(
        self,
        run_id: str,
        case: DiscoveredCase,
        case_index: int,
        total_cases: int,
        download_documents: bool,
        revisit: bool,
        summary: CollectionSummary,
    ) -> None:
        try:
            stored = self._case_pages.obtain(run_id, case, revisit, summary)
        except SourcePausedError:
            raise
        except RECOVERABLE_ERRORS as exc:
            summary.case_pages_failed += 1
            record_run_failure(
                run_repo=self._runs, progress=self._progress, summary=summary,
                run_id=run_id, stage="case_page", target=case.formatted_number, exc=exc,
            )
            return
        if download_documents:
            self._documents.collect_case_documents(run_id, stored, case_index, total_cases, revisit, summary)
