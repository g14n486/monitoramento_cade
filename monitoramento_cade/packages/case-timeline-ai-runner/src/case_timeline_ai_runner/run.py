"""Answer every pack of a JSONL file that is not answered yet, and stop cleanly at the first failure.

A question pack is answered when the answers file has its line; a reading by document (given ``readings_root``) when its folder has an
answer that is not null. The folder is the only record of a reading: it never goes to the answers file, which ``import-answers`` reads.

Each answer is appended and flushed as soon as it arrives, so a run cut short (the daily usage limit is the expected
way for a long run to end) loses nothing: running again resumes where it stopped. The run's own record keeps the
measured usage reported by the CLI next to how many packs were answered and why the run stopped.
"""

import json
import tempfile
import threading
import time
from collections.abc import Callable
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from case_timeline_ai_runner.model_call import DEFAULT_EFFORT, CallResult, call_model
from case_timeline_ai_runner.reading_files import already_read, is_reading, write_reading
from run_toolkit.code_version import current_code_version

RUNNER_SCHEMA = "case-timeline-ai-runner.run/1"
RUNNER_NAME = "case-timeline-ai-runner"
_USAGE_KEYS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")


@dataclass
class RunTotals:
    answered: int = 0
    no_answer: int = 0
    readings: int = 0
    cost_usd: float = 0.0
    usage: dict[str, int] = field(default_factory=lambda: dict.fromkeys(_USAGE_KEYS, 0))
    stopped_by: str = ""

    def add(self, result: CallResult) -> None:
        self.cost_usd += result.cost_usd
        for key in _USAGE_KEYS:
            self.usage[key] += int(result.usage.get(key, 0) or 0)


def read_jsonl(path: Path) -> list[dict[str, object]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def pending_packs(packs: list[dict[str, object]], answers: list[dict[str, object]], variables: set[str], limit: int) -> list[dict[str, object]]:
    done = {str(answer.get("pack_id")) for answer in answers}
    waiting = [p for p in packs if str(p["pack_id"]) not in done and (not variables or p["variable"] in variables)]
    return waiting[:limit] if limit else waiting


def packs_to_answer(packs: list[dict[str, object]], answers: list[dict[str, object]], variables: set[str], limit: int, *, readings_root: Path | None,
                    model: str, effort: str) -> list[dict[str, object]]:
    """What ``run`` would send: question packs by the answers file; readings by their folder (for this model and effort), when there is one."""
    if readings_root is None:
        return pending_packs(packs, answers, variables, limit)
    readings = [p for p in packs if is_reading(p) and not already_read(readings_root, p, model, effort) and (not variables or p["variable"] in variables)]
    todo = pending_packs([p for p in packs if not is_reading(p)], answers, variables, 0) + readings
    return todo[:limit] if limit else todo


def runner_version() -> str:
    """Name and version of this program, stamped on every answer so that a later change of method can be traced to it."""
    try:
        return f"{RUNNER_NAME} {version(RUNNER_NAME)}"
    except PackageNotFoundError:
        return f"{RUNNER_NAME} desconhecida"


def run_packs(packs_path: Path, answers_path: Path, *, model: str, effort: str = DEFAULT_EFFORT, workers: int = 3, limit: int = 0,
              variables: set[str] | None = None, caller: Callable[[dict[str, object], str, str, str], CallResult] = call_model,
              readings_root: Path | None = None) -> dict[str, object]:
    """``readings_root``: where a reading by document is kept (reading_files); a pack already read there is not sent again."""
    started_at, clock = datetime.now(UTC).isoformat(timespec="seconds"), time.perf_counter()
    if readings_root is None and any(is_reading(p) for p in read_jsonl(packs_path)):
        raise ValueError("Pacotes de leitura por documento sem pasta de leituras: passe --leituras ou --config com [paths] data."
                         " Sem a pasta, a resposta não seria importada por nada e a chamada seria paga à toa.")
    todo = packs_to_answer(read_jsonl(packs_path), read_jsonl(answers_path), variables or set(), limit, readings_root=readings_root, model=model, effort=effort)
    runner, code = runner_version(), current_code_version()
    totals, lock, stop = RunTotals(), threading.Lock(), threading.Event()
    answers_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ai-runner-") as workdir, answers_path.open("a", encoding="utf-8") as out:
        def handle(pack: dict[str, object]) -> None:
            if stop.is_set():
                return
            result = caller(pack, model, workdir, effort)
            with lock:
                totals.add(result)
                if result.error:
                    if not stop.is_set():
                        totals.stopped_by = f"pacote {pack['pack_id']}: {result.error}"
                    stop.set()
                    return
                response = result.response or {"answer": None, "reason": "sem resposta"}
                totals.answered += 1
                totals.no_answer += response.get("answer") is None and "categoria" not in response
                if readings_root is not None and is_reading(pack):
                    write_reading(readings_root, pack, result, model=model, effort=effort, code=code, runner=runner)
                    totals.readings += 1
                    return
                out.write(json.dumps({"pack_id": pack["pack_id"], **response, "model": model, "effort": effort, "runner": runner,
                                     "git_commit": code.git_commit, "code_modified": code.modified, "usage": result.usage, "cost_usd": result.cost_usd},
                                     ensure_ascii=False) + "\n")
                out.flush()

        _run_pool(todo, handle, workers, stop)
    record = {"schema": RUNNER_SCHEMA, "model": model, "effort": effort, "runner": runner, "git_commit": code.git_commit,
              "code_modified": code.modified, "started_at": started_at, "seconds": round(time.perf_counter() - clock, 1),
              "files": {"packs": str(packs_path), "answers": str(answers_path), "leituras": str(readings_root or "")},
              "metrics": {"pendentes_no_inicio": len(todo), "respondidos": totals.answered, "sem_resposta": totals.no_answer,
                          "restantes": len(todo) - totals.answered, "leituras_gravadas": totals.readings, "parou_por": totals.stopped_by or "concluido",
                          "uso_medido": {**totals.usage, "custo_usd_equivalente": round(totals.cost_usd, 4)},
                          "aviso": "Uso medido pelo CLI do Claude Code (tokens reais); o custo é o equivalente em preço de API, não uma cobrança."}}
    answers_path.with_name(answers_path.name + ".runner.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return record


def _run_pool(todo: list[dict[str, object]], handle: Callable[[dict[str, object]], None], workers: int, stop: threading.Event) -> None:
    """At most ``workers`` calls in flight; nothing new starts once a call failed."""
    queue = iter(todo)
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        running: set[Future[None]] = set()
        while True:
            while len(running) < max(1, workers) and not stop.is_set():
                pack = next(queue, None)
                if pack is None:
                    break
                running.add(pool.submit(handle, pack))
            if not running:
                return
            done, running = wait(running, return_when=FIRST_COMPLETED)
            for future in done:
                future.result()
