"""Real-time .log writer and structured run summary for collection monitoring."""

import logging
import os
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path


@dataclass(frozen=True, slots=True)
class RunErrorRecord:
    """Single non-fatal error captured during a collection run."""

    stage: str
    target: str
    error_type: str
    message: str
    diagnostic_cache_path: str = ""


@dataclass(frozen=True, slots=True)
class TrafficTotals:
    """What one run sent to a source: requests by kind, bytes received and how many times it rested."""

    requests_by_kind: dict[str, int] = field(default_factory=dict)
    bytes_received: int = 0
    rests: int = 0

    def to_dict(self) -> dict[str, object]:
        return {"requests_by_kind": dict(self.requests_by_kind), "bytes_received": self.bytes_received, "rests": self.rests}

    def report_line(self) -> str:
        by_kind = ", ".join(f"{kind}={count}" for kind, count in self.requests_by_kind.items()) or "nenhuma"
        total = sum(self.requests_by_kind.values())
        return f"  Tráfego          : requisicoes={total} ({by_kind}) | recebidos={self.bytes_received / 1048576:.1f} MiB | descansos={self.rests}"


@dataclass(slots=True)
class CollectionSummary:
    """Mutable accumulator for run progress, errors, and end-of-run summary."""

    run_id: str
    command_name: str
    started_monotonic: float = field(default_factory=time.monotonic)
    windows_succeeded: int = 0
    windows_failed: int = 0
    cases_discovered: int = 0
    total_cases_in_db: int = 0
    case_pages_collected: int = 0
    case_pages_reused: int = 0
    case_pages_failed: int = 0
    documents_downloaded: int = 0
    documents_reused: int = 0
    documents_restricted: int = 0
    documents_failed: int = 0
    documents_out_of_scope: int = 0
    traffic: TrafficTotals = field(default_factory=TrafficTotals)
    errors: list[RunErrorRecord] = field(default_factory=list)

    def record_error(
        self,
        stage: str,
        target: str,
        error_type: str,
        message: str,
        diagnostic_cache_path: str = "",
    ) -> None:
        self.errors.append(
            RunErrorRecord(
                stage=stage,
                target=target,
                error_type=error_type,
                message=message,
                diagnostic_cache_path=diagnostic_cache_path,
            )
        )

    def counters(self) -> dict[str, int]:
        """Counters persisted on the run row when it finishes."""
        return {
            name: getattr(self, name)
            for name in (
                "windows_succeeded", "windows_failed", "cases_discovered", "case_pages_collected",
                "case_pages_reused", "case_pages_failed", "documents_downloaded", "documents_reused",
                "documents_restricted", "documents_failed",
            )
        }

    def duration_seconds(self) -> float:
        return round(time.monotonic() - self.started_monotonic, 2)

    def resolve_status(self, paused_by_source: bool = False) -> str:
        if paused_by_source:
            return "paused_by_source"
        if self.errors:
            return "completed_with_errors"
        return "completed"

    def to_dict(self, status: str, log_path: Path | None = None) -> dict[str, object]:
        return {
            "run_id": self.run_id,
            "command": self.command_name,
            "status": status,
            "duration_seconds": self.duration_seconds(),
            "windows_succeeded": self.windows_succeeded,
            "windows_failed": self.windows_failed,
            "cases_discovered": self.cases_discovered,
            "total_cases_in_db": self.total_cases_in_db,
            "case_pages_collected": self.case_pages_collected,
            "case_pages_reused": self.case_pages_reused,
            "case_pages_failed": self.case_pages_failed,
            "documents_downloaded": self.documents_downloaded,
            "documents_reused": self.documents_reused,
            "documents_restricted": self.documents_restricted,
            "documents_failed": self.documents_failed,
            "documents_out_of_scope": self.documents_out_of_scope,
            "traffic": self.traffic.to_dict(),
            "error_count": len(self.errors),
            "log_path": str(log_path) if log_path else "",
        }

    def format_report_lines(self, status: str, log_path: Path | None = None) -> list[str]:
        lines = [
            "=" * 60,
            f"RESUMO DA COLETA | comando={self.command_name} | status={status} | duracao={self.duration_seconds():.2f}s",
            f"  Janelas de busca : ok={self.windows_succeeded} | falhas={self.windows_failed}",
            f"  Processos        : descobertos={self.cases_discovered} | total_na_base={self.total_cases_in_db}",
            f"  Paginas de caso  : coletadas={self.case_pages_collected} | cache={self.case_pages_reused} | falhas={self.case_pages_failed}",
            f"  Documentos       : baixados={self.documents_downloaded} | ja_na_base={self.documents_reused} | restritos={self.documents_restricted} | fora_do_escopo={self.documents_out_of_scope} | falhas={self.documents_failed}",
            self.traffic.report_line(),
            f"  Erros registrados ({len(self.errors)}):",
        ]
        for error in self.errors:
            cache_note = f" [html={error.diagnostic_cache_path}]" if error.diagnostic_cache_path else ""
            lines.append(f"    - [{error.stage}] {error.target}: {error.error_type}: {error.message}{cache_note}")
        if log_path is not None:
            lines.append(f"  Arquivo de log   : {log_path}")
        lines.append("=" * 60)
        return lines


LOG_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"


@contextmanager
def open_run_log(logs_dir: Path, source_name: str, command_name: str, run_id: str, level: str = "INFO") -> Iterator[Path]:
    """Route the standard ``logging`` records of one run to a timestamped file.

    ``StreamHandler.emit`` flushes after every record, so the file can be followed
    with ``tail -f``. ``<source>/latest.log`` always points to the newest run.
    """
    source_logs_dir = logs_dir / source_name
    source_logs_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    log_path = source_logs_dir / f"{timestamp}_{command_name}_{run_id[:8]}.log"
    _update_latest_symlink(source_logs_dir / "latest.log", log_path.name)

    handler = logging.FileHandler(log_path, encoding="utf-8")
    handler.setFormatter(logging.Formatter(LOG_FORMAT, datefmt="%Y-%m-%d %H:%M:%S"))
    root = logging.getLogger()
    previous_level = root.level
    root.addHandler(handler)
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    try:
        yield log_path
    finally:
        root.removeHandler(handler)
        root.setLevel(previous_level)
        handler.close()


def _update_latest_symlink(latest_link: Path, target_name: str) -> None:
    temp_link = latest_link.with_name(f".latest.{os.getpid()}.tmp")
    temp_link.unlink(missing_ok=True)
    os.symlink(target_name, temp_link)
    os.replace(temp_link, latest_link)
