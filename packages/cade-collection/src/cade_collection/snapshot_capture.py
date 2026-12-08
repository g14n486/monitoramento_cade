import json
import logging
import time
from contextlib import closing, nullcontext

from cade_shared.http_models import HttpResponse

log = logging.getLogger(__name__)


class SnapshotCapture:
    def __init__(self, evidence_repository, sei_session, observation):
        self.evidence_repository = evidence_repository
        self.sei_session = sei_session
        self.observation = observation

    def capture_snapshot(self, item, request, interpret, *, max_age=0):
        current = self.evidence_repository.find_snapshot(self.observation, item)
        if current and self.evidence_repository.original_path(current["sha256"]).is_file():
            log.info("checkpoint %s", item)
            parsed = json.loads(current["parsed"])
            if item.endswith("/inventory") and "processo" not in parsed:
                response = HttpResponse(current["url"], self.evidence_repository.original_path(current["sha256"]),
                                        current["media"])
                parsed = interpret(response)
                self.evidence_repository.record_snapshot(self.observation, item, response, parsed)
            return parsed
        previous = self.evidence_repository.find_latest_snapshot(item)
        if previous and not self.evidence_repository.original_path(previous["sha256"]).is_file():
            previous = None
        if previous and item.endswith("/inventory") and "processo" not in json.loads(previous["parsed"]):
            max_age = 0
        if previous and max_age and time.time() - previous["captured"] <= max_age:
            log.info("reutilizado %s", item)
            self.evidence_repository.reuse_snapshot(self.observation, previous)
            return json.loads(previous["parsed"])
        validators = previous if previous and previous["url"] == request.url and request.fields is None else None
        response = self.sei_session.fetch(request, validators)
        if response is None:  # HTTP 304: interpret the confirmed bytes in the current context.
            response = HttpResponse(validators["url"], self.evidence_repository.original_path(validators["sha256"]),
                                validators["media"], validators["etag"], validators["modified"])
            resource = nullcontext(response)
        else:
            resource = closing(response)
        with resource:
            try:
                parsed = interpret(response)
            except ValueError as exc:
                self.evidence_repository.record_rejected_response(self.observation, item, response, str(exc))
                raise
            self.evidence_repository.record_snapshot(self.observation, item, response, parsed, parsed.get("cases", ()))
            log.info("confirmado %s", item)
            return parsed

