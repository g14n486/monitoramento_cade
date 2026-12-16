"""Real-time progress reporting to .log and optional TTY/non-TTY terminal stream."""

import logging
from typing import TextIO

from sei_collector.collection.run_log import CollectionSummary
from case_store.run_repository import RunRepository


LOG = logging.getLogger(__name__)


class ProgressReporter:
    """Formats and emits real-time progress counters (coletados / faltam / %)."""

    def __init__(self, stream: TextIO | None = None) -> None:
        self._log = LOG
        self._stream = stream
        self._is_tty = bool(stream is not None and getattr(stream, "isatty", lambda: False)())
        self._has_inline_line = False

    def start_discovery(self, total_windows: int) -> None:
        message = f"Iniciando busca no SEI: {total_windows} janela(s) programada(s)"
        self._log.info(message)
        self._emit_line(message)

    def update_search_page(
        self,
        window_index: int,
        total_windows: int,
        seen_in_window: int,
        total_in_window: int,
    ) -> None:
        remaining_windows = max(0, total_windows - window_index)
        remaining_cases = max(0, total_in_window - seen_in_window)
        message = (
            f"[Busca {window_index}/{total_windows} | faltam {remaining_windows} janelas] "
            f"página: {seen_in_window}/{total_in_window} processos na janela (faltam {remaining_cases})"
        )
        self._log.info(message)
        if self._is_tty:
            self._emit_inline(message)

    def complete_search_window(
        self,
        window_index: int,
        total_windows: int,
        window_key: str,
        found_in_window: int,
        unique_total: int,
    ) -> None:
        remaining = max(0, total_windows - window_index)
        message = (
            f"[Busca {window_index}/{total_windows} | faltam {remaining}] "
            f"{window_key}: +{found_in_window} processo(s) (descobertos: {unique_total})"
        )
        self._log.info(message)
        self._emit_line(message)

    def start_cases(self, total_cases: int, *, download_documents: bool) -> None:
        if total_cases == 0:
            message = "Nenhum processo pendente para coletar."
        else:
            action = "coleta de páginas e documentos" if download_documents else "coleta de páginas de caso"
            message = f"Iniciando {action} de {total_cases} processo(s)..."
        self._log.info(message)
        self._emit_line(message)

    def update_document(
        self,
        case_index: int,
        total_cases: int,
        doc_index: int,
        total_docs: int,
        target_label: str,
        *,
        newly_downloaded: bool = True,
    ) -> None:
        remaining_cases = max(0, total_cases - case_index)
        remaining_docs = max(0, total_docs - doc_index)
        message = (
            f"[Processo {case_index}/{total_cases} (faltam {remaining_cases}) | "
            f"Peças {doc_index}/{total_docs} (faltam {remaining_docs})] {target_label}"
        )
        if newly_downloaded:
            self._log.info(message)
        else:
            self._log.debug(message)
        if self._is_tty:
            self._emit_inline(message)

    def complete_case(
        self,
        case_index: int,
        total_cases: int,
        case_number: str,
        summary: CollectionSummary,
        *,
        download_documents: bool = True,
    ) -> None:
        remaining = max(0, total_cases - case_index)
        pct = (case_index / total_cases) * 100.0 if total_cases else 100.0
        cases_ok = summary.case_pages_collected + summary.case_pages_reused
        if download_documents:
            docs_ok = summary.documents_downloaded + summary.documents_reused
            message = (
                f"[Processos {case_index}/{total_cases} ({pct:.1f}%) | "
                f"coletados: {cases_ok}, falhas: {summary.case_pages_failed} | "
                f"faltam: {remaining} | docs ok: {docs_ok}, falhas: {summary.documents_failed}] "
                f"{case_number}"
            )
        else:
            message = (
                f"[Processos {case_index}/{total_cases} ({pct:.1f}%) | "
                f"coletados: {cases_ok} (novos={summary.case_pages_collected}, "
                f"cache={summary.case_pages_reused}, falhas={summary.case_pages_failed}) | "
                f"faltam: {remaining}] {case_number}"
            )
        self._log.info(message)
        self._emit_line(message)

    def report_error(self, stage: str, target: str, error_type: str, message: str) -> None:
        self._log.error("[%s] %s -> %s: %s", stage, target, error_type, message)
        self._emit_line(f"[ERRO] [{stage}] {target} -> {error_type}: {message}")

    def announce(self, message: str) -> None:
        """Show a notice (e.g. a rest) on its own line; the module that raises it logs it."""
        self._emit_line(message)

    def finish(self) -> None:
        if self._stream is not None and self._has_inline_line:
            self._stream.write("\n")
            self._stream.flush()
            self._has_inline_line = False

    def _emit_inline(self, message: str) -> None:
        if self._stream is None:
            return
        self._stream.write(f"\r\033[K{message}")
        self._stream.flush()
        self._has_inline_line = True

    def _emit_line(self, message: str) -> None:
        if self._stream is None:
            return
        if self._has_inline_line:
            self._stream.write("\n")
            self._has_inline_line = False
        self._stream.write(f"{message}\n")
        self._stream.flush()


def record_run_failure(
    *,
    run_repo: RunRepository,
    progress: ProgressReporter,
    summary: CollectionSummary,
    run_id: str,
    stage: str,
    target: str,
    exc: Exception,
) -> None:
    """Log, display, and persist a non-fatal collection failure."""
    error_type = type(exc).__name__
    message = str(exc)
    progress.report_error(stage, target, error_type, message)
    run_repo.record_error(run_id, stage, target, error_type, message)
    summary.record_error(stage, target, error_type, message)
