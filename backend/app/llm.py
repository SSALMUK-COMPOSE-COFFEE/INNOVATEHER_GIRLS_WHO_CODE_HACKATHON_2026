from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from typing import Any

from llmclient import make_client

from app.config import get_settings

_factory = make_client
_HTTP_STATUS = re.compile(r"http (\d{3})")


def set_client_factory(factory: Callable[..., Any] | None) -> None:
    global _factory
    _factory = make_client if factory is None else factory


def _max_tokens(model: str) -> int:
    if "muse-ember" in model:
        return 8000
    return 4000


def _public_error(status: str, error: object) -> str:
    if status == "invalid_json":
        return "model returned invalid json"
    if status == "budget_exceeded":
        return "model budget exceeded"
    text = str(error or "")
    lowered = text.lower()
    if "timeout" in lowered:
        return "model timeout"
    if "rate_limited" in lowered:
        return "model rate limited"
    match = _HTTP_STATUS.search(text)
    if match:
        return f"model request failed ({match.group(1)})"
    return "model request failed"


def _open_client():
    settings = get_settings()
    model = settings.models[0] if settings.models else ""
    return _factory(
        settings.base_url,
        settings.api_key,
        model,
        timeout_s=90,
        max_retries=2,
        app_title="Receipts",
        include_usage=True,
    )


def run_chain(
    messages: Sequence[dict[str, Any]],
    purpose: str,
    prompt_version: str,
    validate: Callable[[Any], bool],
) -> tuple[Any | None, str | None]:
    settings = get_settings()
    if not settings.api_key or not settings.models:
        return None, "llm not configured"
    client = _open_client()
    if client is None:
        return None, "llm not configured"
    last_error = "model request failed"
    try:
        for model in settings.models:
            try:
                result = client.chat_json(
                    messages,
                    purpose=purpose,
                    prompt_version=prompt_version,
                    max_tokens=_max_tokens(model),
                    model=model,
                )
            except Exception:
                last_error = "model request failed"
                continue
            if result.status == "ok" and validate(result.data):
                return result.data, result.model
            if result.status == "ok":
                last_error = "invalid model output"
            else:
                last_error = _public_error(result.status, result.error)
    finally:
        close = getattr(client, "close", None)
        if close is not None:
            close()
    return None, last_error
