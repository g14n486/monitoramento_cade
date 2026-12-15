"""The standard JSON every command of this package returns: one envelope, the same keys whatever the command did.

Programs read these records (``consolidation`` turns many into one report); people read the Markdown that comes from them.
"""

import json
from collections.abc import Sequence
from pathlib import Path

from case_timeline_ai_filler.answers.answer_validation import Verdict
from case_timeline_ai_filler.packs.pack_builder import PackBatch
from case_timeline_ai_filler.reports.usage_report import build_answer_report, build_export_report

RUN_SCHEMA = "case-timeline-ai-filler.run/1"
ENVELOPE_KEYS = ("schema", "command", "scope", "model", "started_at", "seconds", "files", "metrics")


def export_run_record(batch: PackBatch, build_seconds: float, started_at: str, packs_file: str) -> dict[str, object]:
    return _envelope("export-packs", batch.packs, None, started_at, build_seconds, {"packs": packs_file},
                     build_export_report(batch, build_seconds))


def answer_run_record(packs: Sequence[dict[str, object]], answered: Sequence[tuple[dict[str, object], dict[str, object], Verdict]], *, started_at: str,
                      seconds: float, model: str, packs_file: str, answers_file: str) -> dict[str, object]:
    return _envelope("import-answers", packs, model, started_at, seconds, {"packs": packs_file, "answers": answers_file}, build_answer_report(packs, answered))


def _envelope(command: str, packs: Sequence[dict[str, object]], model: str | None, started_at: str, seconds: float, files: dict[str, str],
              metrics: dict[str, object]) -> dict[str, object]:
    scope = {"cases": sorted({str(p["case"]["number"]) for p in packs}), "variables": sorted({str(p["variable"]) for p in packs})}  # type: ignore[index]
    return {"schema": RUN_SCHEMA, "command": command, "scope": scope, "model": model, "started_at": started_at, "seconds": round(seconds, 2),
            "files": files, "metrics": metrics}


def write_run_record(stem: Path, record: dict[str, object]) -> Path:
    path = stem.with_name(stem.name + ".run.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def read_run_record(path: Path) -> dict[str, object]:
    record = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(record, dict) or record.get("schema") != RUN_SCHEMA or not all(key in record for key in ENVELOPE_KEYS):
        raise ValueError(f"{path}: não é um registro de execução ({RUN_SCHEMA})")
    return record
