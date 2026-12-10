"""Ethical HTTP client for SEI with in-memory cookies and persisted rate/block controls."""

import re
import tempfile
import time
from collections.abc import Callable
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from http.client import HTTPException
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, Request, build_opener

from sei_collector.settings import SeiSourceConfig
from sei_collector.errors import SourceCooldownError, SourceSuspendedError, TransportError
from sei_collector.portal.http_models import HttpRequest, HttpResponse
from sei_collector.portal.traffic import TrafficMeter, classify_request
from cade_case_store.run_repository import RunRepository


class _CheckedRedirectHandler(HTTPRedirectHandler):
    def __init__(self, validate_url) -> None:
        self._validate_url = validate_url

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self._validate_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class SeiHttpClient:
    """Streams SEI responses via transient .part files and keeps cookies strictly in memory."""

    SOURCE_NAME = "sei"

    def __init__(
        self, config: SeiSourceConfig, run_repo: RunRepository, cache_root: Path, *, announce: Callable[[str], None] | None = None,
    ) -> None:
        self._config = config
        self._run_repo = run_repo
        self._temp_dir = cache_root / "sei" / "tmp"
        self._challenge_dir = cache_root / "sei" / "challenges"
        self.host = urlsplit(config.base_url).hostname or ""
        self.traffic = TrafficMeter(config.session_budget, cache_root / "sei" / "traffic_session.json", announce=announce)
        self._opener = build_opener(_CheckedRedirectHandler(self._validate_url), HTTPCookieProcessor(CookieJar()))

    def fetch(self, request: HttpRequest) -> HttpResponse:
        self._validate_url(request.url)
        headers = dict(self._config.headers)
        headers["Accept"] = "text/html,application/pdf,*/*"
        payload = None if request.fields is None else urlencode(request.fields).encode()
        http_request = Request(request.url, data=payload, headers=headers)
        kind = classify_request(request)
        self._refuse_if_suspended()
        self.traffic.rest_if_session_spent()
        deadline = time.monotonic() + self._config.retry_budget_seconds

        last_failure: Exception = TransportError("Falha desconhecida de transporte.")
        for attempt in range(1, self._config.max_attempts + 1):
            self._wait_for_pacing(deadline)
            self._run_repo.set_source_delay(self.SOURCE_NAME, self.host, time.time() + self._config.min_interval_seconds)
            try:
                response = self._download(http_request, deadline)
            except HTTPError as exc:
                self.traffic.record(kind, 0)
                exc.close()
                if exc.code == 403:
                    self._run_repo.suspend_source(self.SOURCE_NAME, self.host, f"HTTP 403 após {self.traffic.describe_session()}")
                    raise SourceSuspendedError("Fonte suspensa após HTTP 403.") from exc
                if exc.code != 429 and not 500 <= exc.code < 600:
                    raise
                delay = _compute_retry_delay(exc, attempt, self._config.default_retry_after_seconds)
                last_failure = exc
            except (URLError, TimeoutError, ConnectionError, HTTPException) as exc:
                delay = float(2 ** (attempt - 1))
                last_failure = exc
            else:
                self.traffic.record(kind, response.size())
                self._suspend_on_challenge(response)
                return response

            next_allowed = time.time() + max(self._config.min_interval_seconds, delay)
            self._run_repo.set_source_delay(self.SOURCE_NAME, self.host, next_allowed)
            if time.monotonic() + delay >= deadline:
                raise SourceCooldownError(f"Limite de espera excedido em {self.host}: {last_failure}") from last_failure

        raise TransportError(f"Falha de transporte em {self.host}: {last_failure}") from last_failure

    def _suspend_on_challenge(self, response: HttpResponse) -> None:
        challenge = classify_access_challenge(response)
        if not challenge:
            return
        page = response.read(_CHALLENGE_PAGE_BYTES)
        saved = self._save_challenge_page(page, challenge)
        response.close()
        session = self.traffic.describe_session()
        transaction = _block_transaction_id(page)
        support = f"; ID da transação {transaction} (informe a {_SUPPORT_EMAIL})" if transaction else ""
        self._run_repo.suspend_source(
            self.SOURCE_NAME, self.host, f"Desafio de acesso ({challenge}) após {session}{support}; página recebida em {saved}",
        )
        raise SourceSuspendedError(f"SEI apresentou desafio de acesso ({challenge}) após {session}{support}. Fonte suspensa. Página: {saved}")

    def _save_challenge_page(self, page: bytes, challenge: str) -> Path:
        """Keep the page the source sent instead of the case, so a person can see what was asked (never solved by code)."""
        self._challenge_dir.mkdir(parents=True, exist_ok=True)
        path = self._challenge_dir / f"{datetime.now(timezone.utc):%Y%m%dT%H%M%S%f}_{challenge}.html"
        path.write_bytes(page)
        return path

    def _validate_url(self, url: str) -> None:
        parsed = urlsplit(url)
        if (
            parsed.scheme != "https"
            or parsed.hostname not in self._config.allowed_hosts
            or parsed.username
            or parsed.password
            or parsed.port not in (None, 443)
        ):
            raise ValueError(f"URL fora das origens HTTPS configuradas: {url}")

    def _refuse_if_suspended(self) -> None:
        control = self._run_repo.get_source_control(self.SOURCE_NAME)
        if control is not None and control.suspended_reason:
            raise SourceSuspendedError(f"Fonte suspensa: {control.suspended_reason}")

    def _wait_for_pacing(self, deadline: float) -> None:
        self._refuse_if_suspended()
        control = self._run_repo.get_source_control(self.SOURCE_NAME)
        if control is None:
            return
        remaining_delay = max(0.0, control.next_allowed_epoch - time.time())
        if time.monotonic() + remaining_delay >= deadline:
            when = datetime.fromtimestamp(control.next_allowed_epoch, timezone.utc).isoformat()
            raise SourceCooldownError(f"Fonte em pausa até {when}")
        if remaining_delay > 0:
            time.sleep(remaining_delay)

    def _download(self, request: Request, deadline: float) -> HttpResponse:
        remaining = max(0.01, deadline - time.monotonic())
        timeout = min(self._config.connect_timeout_seconds, remaining)
        with self._opener.open(request, timeout=timeout) as stream:
            limit = self._config.max_download_mib * 1024 * 1024
            length = stream.headers.get("Content-Length")
            if length and int(length) > limit:
                raise ValueError("Resposta excede o limite de download.")
            self._temp_dir.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=self._temp_dir, suffix=".part", delete=False) as part:
                part_path = Path(part.name)
                try:
                    self._copy_stream(stream, part, limit, deadline)
                    if length and part.tell() != int(length):
                        raise ConnectionError("Transferência interrompida.")
                    return HttpResponse(
                        url=stream.url,
                        body=part_path,
                        media=stream.headers.get_content_type(),
                        charset=stream.headers.get_content_charset() or "",
                    )
                except BaseException:
                    part.close()
                    part_path.unlink(missing_ok=True)
                    raise

    def _copy_stream(self, stream, part, limit: int, deadline: float) -> None:
        sock = stream.fp.raw._sock
        while not stream.isclosed():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Orçamento de tempo esgotado.")
            sock.settimeout(min(self._config.read_timeout_seconds, remaining))
            chunk = stream.read1(min(65536, limit + 1 - part.tell()))
            if not chunk:
                break
            if part.tell() + len(chunk) > limit:
                raise ValueError("Resposta excede o limite de download.")
            part.write(chunk)


def _compute_retry_delay(exc: HTTPError, attempt: int, default_retry: int) -> float:
    if exc.code == 429 or (exc.code == 503 and exc.headers.get("Retry-After")):
        raw = exc.headers.get("Retry-After", "")
        if raw.isdecimal():
            return float(raw)
        try:
            return max(0.0, parsedate_to_datetime(raw).timestamp() - time.time())
        except (TypeError, ValueError, OverflowError):
            return float(default_retry)
    return float(2 ** (attempt - 1))


_CAPTCHA_FIELD = re.compile(rb"""<(?:input|iframe)\b[^>]*(?:name|id|src)=["'][^"']*(?:txtcaptcha|recaptcha|hcaptcha)""")
_BLOCK_TITLE = re.compile(rb"""<(?:title|h1)[^>]*>\s*(?:access denied|acesso negado|just a moment|acesso bloqueado)""")
# Genuine SEI pages also carry captcha markup (e.g. the case page's "gerar PDF" dialog),
# so a captcha field only signals a challenge when none of the expected content is present.
_EXPECTED_CONTENT_MARKERS = (
    b'id="seisearch"', b"pesquisabarrad", b"sem-resultado", b'id="tblcabecalho"', b'id="tbldocumentos"',
)


CHALLENGE_CAPTCHA, CHALLENGE_BLOCK_PAGE = "captcha", "bloqueio"
_CHALLENGE_PAGE_BYTES = 262144
# The CADE network filter's "Acesso Bloqueado" page (first seen 10/12/2026) names a transaction for its support desk.
_TRANSACTION_ID = re.compile(rb"ID da Transa(?:\xc3\xa7|&ccedil;|\xe7)(?:\xc3\xa3|&atilde;|\xe3)o:\s*(?:<[^>]*>\s*)*(\d+)", re.IGNORECASE)
_SUPPORT_EMAIL = "suporte@cade.gov.br"


def _block_transaction_id(page: bytes) -> str | None:
    match = _TRANSACTION_ID.search(page)
    return match.group(1).decode() if match else None


def classify_access_challenge(response: HttpResponse) -> str | None:
    """``captcha``, ``bloqueio`` (access-denied style page) or None when the response is what the SEI normally serves."""
    prefix = response.read(_CHALLENGE_PAGE_BYTES)
    if response.media not in {"text/html", "application/xhtml+xml"} and not prefix.lstrip().startswith(b"<"):
        return None
    lowered = prefix.lower()
    if _BLOCK_TITLE.search(lowered):
        return CHALLENGE_BLOCK_PAGE
    has_expected_content = any(marker in lowered for marker in _EXPECTED_CONTENT_MARKERS)
    return CHALLENGE_CAPTCHA if _CAPTCHA_FIELD.search(lowered) and not has_expected_content else None


def _is_access_challenge(response: HttpResponse) -> bool:
    return classify_access_challenge(response) is not None
