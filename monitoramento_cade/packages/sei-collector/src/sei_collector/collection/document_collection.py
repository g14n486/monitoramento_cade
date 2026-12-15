"""Downloading the public documents (peças) listed on a case page."""

import logging
from contextlib import closing

from cade_case_store.case_repository import CaseRepository
from sei_collector.settings import CollectorConfig
from sei_collector.errors import SourcePausedError
from sei_collector.portal.http_models import HttpRequest
from cade_case_store.models import StoredCase, StoredProtocol
from sei_collector.collection.progress import ProgressReporter, record_run_failure
from run_toolkit.run_logger import CollectionSummary
from cade_case_store.run_repository import RunRepository
from sei_collector.portal.case_page_parser import detect_document_format
from sei_collector.collection.document_scope import DocumentScope
from sei_collector.collection.document_storage import SeiDocumentStore
from sei_collector.errors import RECOVERABLE_ERRORS
from sei_collector.portal.http_client import SeiHttpClient

LOG = logging.getLogger(__name__)
_NOT_DOWNLOADABLE = {"restricted", "related_case"}


class DocumentCollector:
    """Downloads each public, non-cancelled document of a case within the run's scope exactly once."""

    def __init__(
        self,
        *,
        config: CollectorConfig,
        http_client: SeiHttpClient,
        case_repo: CaseRepository,
        run_repo: RunRepository,
        document_store: SeiDocumentStore,
        document_scope: DocumentScope,
        progress: ProgressReporter,
    ) -> None:
        self._config = config
        self._scope = document_scope
        self._http = http_client
        self._cases = case_repo
        self._runs = run_repo
        self._docs = document_store
        self._progress = progress

    def collect_case_documents(
        self, run_id: str, case: StoredCase, case_index: int, total_cases: int, revisit: bool, summary: CollectionSummary,
    ) -> None:
        summary.documents_restricted += sum(1 for p in case.protocols if p.access_status == "restricted")
        downloadable = [p for p in case.protocols if p.access_status not in _NOT_DOWNLOADABLE and not p.is_cancelled]
        actionable = [p for p in downloadable if self._scope.includes(p.document_type)]
        summary.documents_out_of_scope += len(downloadable) - len(actionable)
        for doc_index, protocol in enumerate(actionable, start=1):
            self._collect_one(run_id, case, protocol, (case_index, total_cases, doc_index, len(actionable)), revisit, summary)

    def _collect_one(
        self,
        run_id: str,
        case: StoredCase,
        protocol: StoredProtocol,
        position: tuple[int, int, int, int],
        revisit: bool,
        summary: CollectionSummary,
    ) -> None:
        target = f"{case.formatted_number}:{protocol.sei_document_id}"
        if not protocol.public_url or protocol.access_status == "missing_url":
            self._record_failure(run_id, summary, target, ValueError("Peça sem link público ou restrição explícita"))
            return
        if not revisit and self._is_already_stored(protocol):
            summary.documents_reused += 1
            self._progress.update_document(*position, f"{target} (já na base)", newly_downloaded=False)
            return
        try:
            saved = self._download(case, protocol)
        except SourcePausedError:
            raise
        except RECOVERABLE_ERRORS as exc:
            self._record_failure(run_id, summary, target, exc)
            return
        summary.documents_downloaded += 1
        self._progress.update_document(*position, f"{target} -> {saved}", newly_downloaded=True)

    def _is_already_stored(self, protocol: StoredProtocol) -> bool:
        return bool(protocol.current_file_path) and (self._config.paths.data / protocol.current_file_path).is_file()

    def _download(self, case: StoredCase, protocol: StoredProtocol) -> str:
        with closing(self._http.fetch(HttpRequest(protocol.public_url))) as response:
            file_format = detect_document_format(response)
            saved = self._docs.save_document(case.normalized_number, protocol.sei_document_id, response, file_format)
        self._cases.record_protocol_file(
            normalized_number=case.normalized_number,
            sei_document_id=protocol.sei_document_id,
            sha256=saved.sha256,
            file_format=file_format,
            byte_size=saved.byte_size,
            relative_path=saved.relative_path,
            source_url=protocol.public_url,
        )
        return saved.relative_path

    def _record_failure(self, run_id: str, summary: CollectionSummary, target: str, exc: Exception) -> None:
        summary.documents_failed += 1
        record_run_failure(
            run_repo=self._runs, progress=self._progress, summary=summary,
            run_id=run_id, stage="document", target=target, exc=exc,
        )
