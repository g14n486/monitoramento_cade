import hashlib
import os
import re
import tempfile
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from http.client import HTTPException
from http.cookiejar import MozillaCookieJar
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, Request, build_opener

from .exceptions import SourcePaused
from cade_shared.http_models import HttpResponse


class CheckedRedirect(HTTPRedirectHandler):
    def __init__(self, check):
        self.check = check

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.check(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def retry_seconds(value, fallback):
    if value and value.isdecimal():
        return int(value)
    try:
        return max(0, parsedate_to_datetime(value).timestamp() - time.time())
    except (TypeError, ValueError, OverflowError):
        return fallback


def is_challenge(response):
    prefix = response.read(262144)
    if response.media not in {"text/html", "application/xhtml+xml"} and not prefix.lstrip().startswith(b"<"):
        return False
    html = prefix.lower()
    return bool(re.search(rb"""<(?:input|iframe)\b[^>]*(?:name|id|src)=["'][^"']*(?:txtcaptcha|recaptcha|hcaptcha)""", html)
                or re.search(rb"""<(?:title|h1)[^>]*>\s*(?:access denied|acesso negado|just a moment|acesso bloqueado)""", html))


class SeiHttpSession:
    def __init__(self, config, archive, cache, temp=None):
        self.config = config
        self.db = archive.db
        self.temp = (temp or cache) / "sei" / "document_downloads"
        self.cache = cache / "sei" / "search_sessions"
        self.host = urlsplit(config["base_url"]).hostname
        self.session("default")

    def session(self, scope):
        self.cache.mkdir(parents=True, exist_ok=True)
        description = re.sub(r"[^a-zA-Z0-9_-]+", "_", scope.split("/", 1)[-1]).strip("_")[:120]
        session_directory = self.cache / description
        session_directory.mkdir(parents=True, exist_ok=True)
        name = hashlib.sha256(scope.encode()).hexdigest() + ".cookies"
        self.jar = MozillaCookieJar(str(session_directory / name))
        if os.path.isfile(self.jar.filename):
            self.jar.load(ignore_discard=True)
        self.opener = build_opener(CheckedRedirect(self.check_url), HTTPCookieProcessor(self.jar))

    def check_url(self, url):
        parsed = urlsplit(url)
        if (parsed.scheme != "https" or parsed.hostname not in self.config["allowed_hosts"]
                or parsed.username or parsed.password or parsed.port not in (None, 443)):
            raise ValueError("URL fora das origens HTTPS configuradas.")

    def policy(self, delay=0, reason=""):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO host_policy VALUES (?,?,?)",
                            (self.host, time.time() + delay, reason))

    def wait(self, deadline):
        row = self.db.execute("SELECT * FROM host_policy WHERE host=?", (self.host,)).fetchone()
        if not row:
            return
        if row["suspended"]:
            raise SourcePaused(f'Fonte suspensa: {row["suspended"]}')
        delay = max(0, row["resume_at"] - time.time())
        if time.monotonic() + delay >= deadline:
            when = datetime.fromtimestamp(row["resume_at"], timezone.utc).isoformat()
            raise SourcePaused(f"Fonte em pausa até {when}")
        time.sleep(delay)

    def fetch(self, request, validators=None):
        self.check_url(request.url)
        headers = dict(self.config["headers"])
        headers["Accept"] = "text/html,application/pdf,*/*"
        if validators:
            if validators["etag"]:
                headers["If-None-Match"] = validators["etag"]
            if validators["modified"]:
                headers["If-Modified-Since"] = validators["modified"]
        payload = None if request.fields is None else urlencode(request.fields).encode()
        http_request = Request(request.url, data=payload, headers=headers)
        deadline = time.monotonic() + self.config["retry_budget_seconds"]
        for attempt in range(1, self.config["max_attempts"] + 1):
            self.wait(deadline)
            self.policy(self.config["min_interval_seconds"])
            try:
                result = self.download(http_request, deadline)
                if is_challenge(result):
                    result.close()
                    self.policy(reason="Desafio de acesso ou bloqueio HTTP 200")
                    raise SourcePaused("SEI apresentou um desafio de acesso. Fonte suspensa.")
                return result
            except HTTPError as exc:
                exc.close()
                if exc.code == 304 and validators:
                    return None
                if exc.code == 403:
                    self.policy(reason="HTTP 403")
                    raise SourcePaused("Fonte suspensa após HTTP 403.") from exc
                if exc.code != 429 and not 500 <= exc.code < 600:
                    raise
                delay = 2 ** (attempt - 1)
                if exc.code == 429 or (exc.code == 503 and exc.headers.get("Retry-After")):
                    delay = retry_seconds(exc.headers.get("Retry-After"), self.config["default_retry_after_seconds"])
                failure = exc
            except (URLError, TimeoutError, ConnectionError, HTTPException) as exc:
                delay = 2 ** (attempt - 1)
                failure = exc
            self.policy(max(self.config["min_interval_seconds"], delay))
        raise OSError(f"Falha de transporte em {self.host}: {failure}") from failure

    def download(self, request, deadline):
        remaining = max(0.01, deadline - time.monotonic())
        timeout = min(self.config["connect_timeout_seconds"], remaining)
        with self.opener.open(request, timeout=timeout) as stream:
            self.jar.save(ignore_discard=True)
            limit = self.config["max_download_mib"] * 1024 * 1024
            length = stream.headers.get("Content-Length")
            if length and int(length) > limit:
                raise ValueError("Resposta excede o limite de download.")
            self.temp.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=self.temp, suffix=".part", delete=False) as part:
                path = Path(part.name)
                try:
                    self.copy_response(stream, part, limit, deadline)
                    if length and part.tell() != int(length):
                        raise ConnectionError("Transferência interrompida.")
                    return HttpResponse(stream.url, path, stream.headers.get_content_type(),
                                    stream.headers.get("ETag", ""), stream.headers.get("Last-Modified", ""))
                except BaseException:
                    part.close()
                    path.unlink(missing_ok=True)
                    raise

    def copy_response(self, stream, part, limit, deadline):
        # urllib only exposes one timeout. Apply the read timeout after TLS negotiation.
        socket = stream.fp.raw._sock
        while not stream.isclosed():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Orçamento de tempo esgotado.")
            socket.settimeout(min(self.config["read_timeout_seconds"], remaining))
            chunk = stream.read1(min(65536, limit + 1 - part.tell()))
            if not chunk:
                break
            if part.tell() + len(chunk) > limit:
                raise ValueError("Resposta excede o limite de download.")
            part.write(chunk)
