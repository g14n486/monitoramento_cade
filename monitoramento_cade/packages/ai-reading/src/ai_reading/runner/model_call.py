"""One pack, one call to the Claude Code CLI in print mode: no tools, no settings, no MCP, no saved session.

The CLI runs on the user's own Claude subscription (its daily limit), so no API key is needed. The answer is asked
as structured output whose JSON Schema comes from the pack's own ``answer_schema``: closed lists become enums, a
list of party names becomes an array of strings, and ``answer`` may be null (the pack's way to say "the text does
not say"). Whatever comes back is still checked by ``ai-reading import-answers``; nothing here is trusted.
"""

import json
import subprocess
from dataclasses import dataclass, field

from ai_reading.runner.cli_metrics import call_metrics, raw_output

DEFAULT_MODEL = "claude-haiku-5-5"  # the cheapest current model
DEFAULT_TIMEOUT_SECONDS = 180
DEFAULT_EFFORT = "medium"  # the model default; "low" saved ~20% of output tokens in a trial and answered fewer dossiers
_PACK_KEYS_FOR_MODEL = ("variable", "question", "answer_schema", "case", "citacao", "document", "pages", "truncated")
# A fill-in-the-blanks pack shows the statement, its closed blanks, the given facts and the numbered segments; the candidate and the
# anchors stay out (they are for the check in code), and so does ``pages``, which repeats the segments for the size reports.
_CLOZE_KEYS_FOR_MODEL = ("variable", "enunciado", "lacunas", "dados", "trechos")
_CLOZE_OPENING = "Pacote de lacunas (JSON). Complete o 'enunciado' com as opções de 'lacunas', só com base nos 'trechos', no formato pedido."


@dataclass(frozen=True, slots=True)
class CallResult:
    response: dict[str, object] | None  # {"answer", "quote", "page", "contexto", "reason"} when the call worked
    usage: dict[str, object] = field(default_factory=dict)
    cost_usd: float = 0.0
    error: str = ""  # non-empty: the call failed (a usage limit or any other error stops the whole run)
    metrics: dict[str, object] = field(default_factory=dict)  # everything the CLI measured (cli_metrics.call_metrics)
    raw: dict[str, object] = field(default_factory=dict)  # the CLI's whole output without the answer, kept beside a reading


def answer_json_schema(answer_schema: dict[str, object]) -> dict[str, object]:
    properties = {name: ({"type": "string", "enum": list(allowed)} if isinstance(allowed, list) else {"type": "array", "items": {"type": "string"}})
                  for name, allowed in answer_schema.items()}
    answer = {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}
    return {"type": "object", "properties": {"answer": {"anyOf": [answer, {"type": "null"}]}, "quote": {"type": "string"}, "page": {"type": "integer"},
                                             "contexto": {"type": "string"}, "reason": {"type": "string"}},
            "required": ["answer", "quote", "page", "contexto", "reason"], "additionalProperties": False}


def prompt_for(pack: dict[str, object]) -> str:
    if "para_o_modelo" in pack:  # a reading by document names what the model sees; the rest of the pack is for the check in code
        body = {key: pack[key] for key in pack["para_o_modelo"] if key in pack}  # type: ignore[union-attr]
        return str(pack["introducao"]) + "\n\n" + json.dumps(body, ensure_ascii=False, indent=1)
    cloze = _carries_its_schema(pack)
    body = {key: pack[key] for key in (_CLOZE_KEYS_FOR_MODEL if cloze else _PACK_KEYS_FOR_MODEL) if key in pack}
    opening = (_CLOZE_OPENING if cloze else "Pacote de contexto (JSON). Responda à pergunta 'question' só com base nele, no formato pedido.")
    return opening + "\n\n" + json.dumps(body, ensure_ascii=False, indent=1)


def command_for(pack: dict[str, object], model: str, effort: str = DEFAULT_EFFORT) -> list[str]:
    return ["claude", "-p", "--model", model, "--effort", effort, "--tools", "", "--no-session-persistence", "--strict-mcp-config", "--setting-sources", "",
            "--output-format", "json", "--system-prompt", str(pack["instructions"]),
            "--json-schema", json.dumps(_schema_of(pack), ensure_ascii=False)]


def _carries_its_schema(pack: dict[str, object]) -> bool:
    """A fill-in-the-blanks pack brings its complete answer schema (blanks and segment ids as enums); the others are described by ``answer_schema``."""
    return "response_schema" in pack


def _schema_of(pack: dict[str, object]) -> dict[str, object]:
    return pack["response_schema"] if _carries_its_schema(pack) else answer_json_schema(pack["answer_schema"])  # type: ignore[return-value, arg-type]


def call_model(pack: dict[str, object], model: str, workdir: str, effort: str = DEFAULT_EFFORT, timeout: float = DEFAULT_TIMEOUT_SECONDS,
               run=subprocess.run) -> CallResult:
    try:
        completed = run(command_for(pack, model, effort), input=prompt_for(pack), capture_output=True, text=True, cwd=workdir, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return CallResult(None, error=f"{type(exc).__name__}: {exc}")
    return parse_cli_output(completed.returncode, completed.stdout, completed.stderr, model)


def parse_cli_output(returncode: int, stdout: str, stderr: str, requested_model: str = "") -> CallResult:
    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError:
        return CallResult(None, error=f"saída não é JSON (código {returncode}): {(stderr or stdout).strip()[:300]}")
    usage = {key: payload.get("usage", {}).get(key, 0) for key in ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")}
    cost = float(payload.get("total_cost_usd") or 0.0)
    measured = {"metrics": call_metrics(payload, requested_model), "raw": raw_output(payload)}
    if returncode != 0 or payload.get("is_error") or payload.get("subtype") != "success":
        return CallResult(None, usage, cost, f"{payload.get('subtype') or 'erro'}: {str(payload.get('result') or stderr)[:300]}", **measured)
    structured = payload.get("structured_output")
    if not isinstance(structured, dict):
        try:
            structured = json.loads(str(payload.get("result", "")))
        except json.JSONDecodeError:
            return CallResult({"answer": None, "reason": "resposta fora do formato pedido"}, usage, cost, **measured)
    return CallResult(structured, usage, cost, **measured)
