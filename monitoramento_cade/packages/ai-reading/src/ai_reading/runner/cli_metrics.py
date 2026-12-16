"""What the Claude Code CLI reports about one call, kept whole (plan, 5.8): which model actually answered, every kind of token, the price
basis, the times and the shape of the call. Before, only four token counts and the cost survived, and only in the answers file.

``raw_output`` is the whole JSON the CLI printed except ``result`` (the answer itself, kept apart), so a field the CLI adds later is
not lost either.
"""

_TOKEN_FIELDS = {"entrada": "input_tokens", "saida": "output_tokens", "cache_criado": "cache_creation_input_tokens", "cache_lido": "cache_read_input_tokens"}


def call_metrics(payload: dict[str, object], requested_model: str = "") -> dict[str, object]:
    usage = payload.get("usage") if isinstance(payload.get("usage"), dict) else {}
    creation = usage.get("cache_creation") if isinstance(usage.get("cache_creation"), dict) else {}  # type: ignore[union-attr]
    details = usage.get("output_tokens_details") if isinstance(usage.get("output_tokens_details"), dict) else {}  # type: ignore[union-attr]
    used_model, cost_basis = _model_used(payload, requested_model)
    tokens = {name: _int(usage.get(key)) for name, key in _TOKEN_FIELDS.items()}  # type: ignore[union-attr]
    tokens |= {"cache_criado_5m": _int(creation.get("ephemeral_5m_input_tokens")), "cache_criado_1h": _int(creation.get("ephemeral_1h_input_tokens")),  # type: ignore[union-attr]
               "raciocinio": _int(details.get("thinking_tokens"))}  # type: ignore[union-attr]
    return {"modelo_usado": used_model, "tokens": tokens, "custo_usd": float(payload.get("total_cost_usd") or 0.0), "base_custo": cost_basis,  # type: ignore[arg-type]
            "duracao_ms": _int(payload.get("duration_ms")), "duracao_api_ms": _int(payload.get("duration_api_ms")), "ttft_ms": _int(payload.get("ttft_ms")),
            "turnos": _int(payload.get("num_turns")), "stop_reason": str(payload.get("stop_reason") or ""),
            "terminal_reason": str(payload.get("terminal_reason") or ""), "session_id": str(payload.get("session_id") or "")}


def raw_output(payload: dict[str, object]) -> dict[str, object]:
    return {key: value for key, value in payload.items() if key != "result"}


def _model_used(payload: dict[str, object], requested_model: str) -> tuple[str, str]:
    """The model the CLI says answered (``modelUsage``), which may differ from the one asked; the largest by output when there are several."""
    by_model = payload.get("modelUsage")
    if not isinstance(by_model, dict) or not by_model:
        return requested_model, ""
    name, usage = max(by_model.items(), key=lambda item: _int(item[1].get("outputTokens")) if isinstance(item[1], dict) else 0)
    usage = usage if isinstance(usage, dict) else {}
    return str(usage.get("canonicalModel") or name), str(usage.get("costBasis") or "")


def _int(value: object) -> int:
    try:
        return int(value or 0)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0
