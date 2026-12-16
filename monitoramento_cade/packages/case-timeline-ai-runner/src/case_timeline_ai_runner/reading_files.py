"""One folder per reading of a document, never overwritten (plan, 3.2):

    <leituras>/<sha256 do documento>/<prompt_version>__<modelo>__<esforco>__<pack_id>/
        entrada.md      the prompt as sent (system and user)
        pacote.json     the pack as exported (segments, schema, key): enough to check and import the answer without the pack file
        resposta.json   the structured answer, or null
        meta.json       the key, the measured call (cli_metrics) and the code that asked
        cli.json        the CLI's whole output without ``result``

The ``pack_id`` already holds the extractor, the context, the prompt, the schema and the piece; the folder adds the model and the effort.
A folder with a non-null ``resposta.json`` is a reading already made: the runner does not call the model for it again (a null answer is retried). The folder is written under a
temporary name and renamed, so a run cut short never leaves a half reading that would be taken as done.
"""

import hashlib
import json
import re
import shutil
from datetime import UTC, datetime
from pathlib import Path

from case_timeline_ai_runner.model_call import CallResult, prompt_for
from run_toolkit.code_version import CodeVersion

READING_FILES = ("entrada.md", "pacote.json", "resposta.json", "meta.json", "cli.json")


def is_reading(pack: dict[str, object]) -> bool:
    return isinstance(pack.get("leitura"), dict)


def reading_folder(root: Path, pack: dict[str, object], model: str, effort: str) -> Path:
    key = pack["leitura"]["chave"]  # type: ignore[index]
    name = "__".join(_safe(part) for part in (str(pack["prompt_version"]), model, effort, str(pack["pack_id"])))
    return root / _safe(str(key["sha256"])) / name  # type: ignore[index]


def already_read(root: Path, pack: dict[str, object], model: str, effort: str) -> bool:
    """A folder whose answer is null (out of shape, or "sem resposta") is asked again next run; its folder is replaced then."""
    answer = reading_folder(root, pack, model, effort) / "resposta.json"
    return answer.is_file() and answer.read_text(encoding="utf-8").strip() not in ("", "null")


def reading_id(pack: dict[str, object], model: str, effort: str) -> str:
    return "lei-" + hashlib.sha256(f"{pack['pack_id']}|{model}|{effort}".encode("utf-8")).hexdigest()[:16]


def write_reading(root: Path, pack: dict[str, object], result: CallResult, *, model: str, effort: str, code: CodeVersion, runner: str) -> Path:
    folder = reading_folder(root, pack, model, effort)
    temporary = folder.with_name(folder.name + ".tmp")
    shutil.rmtree(temporary, ignore_errors=True)
    temporary.mkdir(parents=True)
    answer = result.response if isinstance(result.response, dict) and "categoria" in result.response else None
    key = pack["leitura"]["chave"]  # type: ignore[index]
    characters = int(pack["leitura"].get("caracteres_texto", 0))  # type: ignore[union-attr]
    meta = {"id_leitura": reading_id(pack, model, effort), "pack_id": pack["pack_id"], **key,  # type: ignore[dict-item]
            "familia": pack["leitura"]["familia"], "orgao": pack["leitura"]["orgao"], "nivel": pack["leitura"]["nivel"],  # type: ignore[index]
            "case_number": pack["case_number"], "source_ref": pack["source_ref"], "sei": pack["documento"]["sei"],  # type: ignore[index]
            "modelo_pedido": model, "esforco": effort, **result.metrics,
            "caracteres_texto_documento": characters, "tokens_texto_documento_estimado": characters // 4,
            "sem_resposta": answer is None, "motivo_sem_resposta": "" if answer is not None else str((result.response or {}).get("reason", "sem resposta")),
            "git_commit": code.git_commit, "code_modified": code.modified, "runner": runner, "executado_em": datetime.now(UTC).isoformat(timespec="milliseconds")}
    system = str(pack["instructions"])
    (temporary / "entrada.md").write_text(f"[system]\n{system}\n\n[user]\n{prompt_for(pack)}\n", encoding="utf-8")
    for name, content in (("pacote.json", pack), ("resposta.json", answer), ("meta.json", meta), ("cli.json", result.raw)):
        (temporary / name).write_text(json.dumps(content, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    shutil.rmtree(folder, ignore_errors=True)  # only a folder without an answer can be here: a read one is never sent again
    temporary.rename(folder)
    return folder


def _safe(part: str) -> str:
    return re.sub(r"[^\w.\-]", "_", part)
