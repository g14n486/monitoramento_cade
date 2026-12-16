"""JSON Lines files: packs go out, answers come back. The only way anything crosses to or from a model."""

import json
from collections.abc import Iterable
from pathlib import Path


def write_jsonl(path: Path, records: Iterable[dict[str, object]]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
            count += 1
    return count


def read_jsonl(path: Path) -> list[dict[str, object]]:
    """Every non-blank line as an object; a bad line is reported by its number."""
    records = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}, linha {number}: JSON inválido ({exc.msg})") from exc
        if not isinstance(record, dict):
            raise ValueError(f"{path}, linha {number}: esperado um objeto JSON")
        records.append(record)
    return records
