"""What the collector sends to the SEI, and the rest it takes once a session has asked enough.

The portal answered ~960 document downloads in 72 uninterrupted minutes with an access challenge (and, on 10/12/2026, ~260
in 50 minutes with only a 30-minute rest in between), while 235 downloads
followed by a two-hour gap passed (docs/sei_portal.md, "Volume e bloqueio"). The session is therefore kept in a file:
back-to-back runs continue the same session, and only a real rest (a pause or an idle gap of the configured length)
starts a new one.
"""

import json
import logging
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from pathlib import Path
from urllib.parse import urlsplit

from run_toolkit.atomic_files import write_file_atomically
from sei_collector.portal.http_models import HttpRequest
from sei_collector.settings import SessionBudget

LOG = logging.getLogger(__name__)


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
_MIB = 1024 * 1024


class RequestKind(StrEnum):
    SEARCH_FORM = "formulario"
    SEARCH = "pesquisa"
    CASE_PAGE = "ficha"
    DOCUMENT = "peca"
    OTHER = "outro"


_KIND_BY_SCRIPT = {
    "md_pesq_processo_exibir.php": RequestKind.CASE_PAGE,
    "md_pesq_documento_consulta_externa.php": RequestKind.DOCUMENT,
}


def classify_request(request: HttpRequest) -> RequestKind:
    """The portal operation a request performs, from its script name and whether it posts the form."""
    script = urlsplit(request.url).path.rsplit("/", 1)[-1]
    if script == "md_pesq_processo_pesquisar.php":
        return RequestKind.SEARCH_FORM if request.fields is None else RequestKind.SEARCH
    return _KIND_BY_SCRIPT.get(script, RequestKind.OTHER)


@dataclass(slots=True)
class _Session:
    started_epoch: float = 0.0
    last_request_epoch: float = 0.0
    requests: int = 0
    bytes_received: int = 0


class TrafficMeter:
    """Counts each request of the run and, across processes, makes the client rest once a session spends its budget."""

    def __init__(
        self,
        budget: SessionBudget,
        state_path: Path,
        *,
        clock: Callable[[], float] = time.time,
        sleep: Callable[[float], None] = time.sleep,
        announce: Callable[[str], None] | None = None,
    ) -> None:
        self._budget = budget
        self._state_path = state_path
        self._clock = clock
        self._sleep = sleep
        self._announce = announce
        self._session = self._load_session()
        self._requests_by_kind: Counter[str] = Counter()
        self._bytes_received = 0
        self._rests = 0

    def rest_if_session_spent(self) -> None:
        """Before a request: start a new session after an idle gap, or sleep out the rest when the budget is spent."""
        rest_seconds = self._budget.rest_minutes * 60
        idle_seconds = self._clock() - self._session.last_request_epoch
        if self._session.requests and idle_seconds >= rest_seconds:
            self._session = _Session()
            return
        if not self._is_session_spent():
            return
        message = f"Descanso de {self._budget.rest_minutes:g} min do SEI: {self.describe_session()}."
        LOG.warning(message)
        if self._announce is not None:
            self._announce(message)
        self._sleep(rest_seconds - idle_seconds)
        self._rests += 1
        self._session = _Session()

    def record(self, kind: RequestKind, byte_count: int) -> None:
        """After a request reached the portal (whatever it answered)."""
        now = self._clock()
        if not self._session.requests:
            self._session.started_epoch = now
        self._session.last_request_epoch = now
        self._session.requests += 1
        self._session.bytes_received += byte_count
        self._requests_by_kind[kind.value] += 1
        self._bytes_received += byte_count
        self._save_session()

    def describe_session(self) -> str:
        minutes = (self._session.last_request_epoch - self._session.started_epoch) / 60
        return (
            f"{self._session.requests} requisições e {self._session.bytes_received / _MIB:.1f} MiB "
            f"em {minutes:.0f} min desde o último descanso"
        )

    def run_totals(self) -> TrafficTotals:
        return TrafficTotals(requests_by_kind=dict(self._requests_by_kind), bytes_received=self._bytes_received, rests=self._rests)

    def _is_session_spent(self) -> bool:
        return self._session.requests >= self._budget.max_requests or self._session.bytes_received >= self._budget.max_mib * _MIB

    def _load_session(self) -> _Session:
        try:
            return _Session(**json.loads(self._state_path.read_text(encoding="utf-8")))
        except FileNotFoundError:
            return _Session()
        except (ValueError, TypeError) as exc:
            LOG.warning("Estado da sessão ilegível em %s (%s); começando uma sessão nova", self._state_path, exc)
            return _Session()

    def _save_session(self) -> None:
        write_file_atomically(self._state_path, json.dumps(asdict(self._session)).encode())
