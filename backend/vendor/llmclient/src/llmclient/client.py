from __future__ import annotations

import email.utils
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

import httpx

from llmclient.budget import BudgetExceeded, BudgetGuard
from llmclient.cache import CacheStore, cache_key
from llmclient.jsonparse import parse_json
from llmclient.messages import count_images
from llmclient.pricing import Pricing, Usage

STATUS_OK = "ok"
STATUS_BUDGET_EXCEEDED = "budget_exceeded"
STATUS_ERROR = "error"
STATUS_INVALID_JSON = "invalid_json"
_ERR_MAX_CHARS = 300
_REJECT_HINTS = ("response_format", "json_object", "json mode", "json_mode")


@dataclass(frozen=True)
class ChatResult:
    data: Any | None
    text: str
    model: str
    usage: Usage
    latency_ms: int
    cost_micro: int
    cache_hit: bool
    status: str
    error: str | None
    key: str | None
    provider_cost: float | None = None

    @property
    def ok(self) -> bool:
        return self.status == STATUS_OK


@dataclass(frozen=True)
class CallRecord:
    purpose: str
    model: str
    usage: Usage
    cost_micro: int
    latency_ms: int
    cache_hit: bool
    status: str
    error: str | None
    key: str | None
    provider_cost: float | None = None
    prompt_version: str = ""


@runtime_checkable
class CallRecorder(Protocol):
    def record(self, record: CallRecord) -> None: ...


@dataclass
class _Outcome:
    response: httpx.Response | None = None
    error: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)


def _required(name: str, value: str | None) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} is required")
    return value.strip()


def _snippet(response: httpx.Response) -> str:
    try:
        text = response.text
    except Exception:
        text = ""
    text = " ".join(text.split())
    return text[:_ERR_MAX_CHARS]


def _seconds(raw: Any) -> float | None:
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        return max(float(raw), 0.0)
    if not isinstance(raw, str) or not raw.strip():
        return None
    raw = raw.strip()
    try:
        return max(float(raw), 0.0)
    except ValueError:
        pass
    try:
        when = email.utils.parsedate_to_datetime(raw)
    except (TypeError, ValueError):
        return None
    if when is None:
        return None
    return max(when.timestamp() - time.time(), 0.0)


def _body(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return None


def _error_obj(body: Any) -> Mapping[str, Any] | None:
    if isinstance(body, Mapping):
        error = body.get("error")
        if isinstance(error, Mapping):
            return error
    return None


def _metadata_retry(error: Mapping[str, Any] | None) -> float | None:
    if error is None:
        return None
    metadata = error.get("metadata")
    if not isinstance(metadata, Mapping):
        return None
    for name in ("retry_after", "retry_after_seconds", "retryAfter"):
        value = _seconds(metadata.get(name))
        if value is not None:
            return value
    value = metadata.get("retry_after_ms")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return max(float(value) / 1000, 0.0)
    headers = metadata.get("headers")
    if isinstance(headers, Mapping):
        lowered = {str(k).lower(): v for k, v in headers.items()}
        value = _seconds(lowered.get("retry-after"))
        if value is not None:
            return value
        reset = lowered.get("x-ratelimit-reset")
        try:
            reset_ms = float(reset)
        except (TypeError, ValueError):
            reset_ms = None
        if reset_ms is not None:
            return max(reset_ms / 1000 - time.time(), 0.0)
    return None


def _retry_after(response: httpx.Response) -> float | None:
    value = _seconds(response.headers.get("retry-after"))
    if value is not None:
        return value
    return _metadata_retry(_error_obj(_body(response)))


def _limit_source(error: Mapping[str, Any] | None) -> str | None:
    if error is None:
        return None
    metadata = error.get("metadata")
    if isinstance(metadata, Mapping) and isinstance(metadata.get("limit_source"), str):
        return metadata["limit_source"]
    return None


def _error_code(error: Mapping[str, Any]) -> int | None:
    code = error.get("code")
    if isinstance(code, bool):
        return None
    if isinstance(code, int):
        return code
    if isinstance(code, str) and code.strip().isdigit():
        return int(code.strip())
    return None


def _describe(status: int, response: httpx.Response, error: Mapping[str, Any] | None) -> str:
    detail = _snippet(response)
    if status == 429:
        source = _limit_source(error) or ""
        label = "rate_limited:upstream" if "upstream" in source.lower() else "rate_limited"
        return f"{label}: http 429: {detail}"
    return f"http {status}: {detail}"


def _is_format_rejection(response: httpx.Response) -> bool:
    status = response.status_code
    if status < 400:
        error = _error_obj(_body(response))
        status = (_error_code(error) or 0) if error is not None else 0
    if status not in (400, 422):
        return False
    body = _snippet(response).lower()
    return any(hint in body for hint in _REJECT_HINTS)


def _int(value: Any) -> int:
    if isinstance(value, bool):
        return 0
    if isinstance(value, (int, float)):
        return max(int(value), 0)
    return 0


def _content_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        pieces = []
        for part in content:
            if isinstance(part, Mapping) and isinstance(part.get("text"), str):
                pieces.append(part["text"])
            elif isinstance(part, str):
                pieces.append(part)
        return "".join(pieces)
    return ""


class LLMClient:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        *,
        timeout_s: float = 60.0,
        max_retries: int = 3,
        backoff_base_s: float = 0.5,
        backoff_max_s: float = 8.0,
        pricing: Pricing = Pricing(),
        cache: CacheStore | None = None,
        recorder: CallRecorder | None = None,
        budget: BudgetGuard | None = None,
        transport: httpx.BaseTransport | None = None,
        proxy: str | None = None,
        sleep: Callable[[float], Any] = time.sleep,
        json_mode: bool = True,
        temperature: float = 0.0,
        app_url: str | None = None,
        app_title: str | None = None,
        include_usage: bool = False,
        extra_body: Mapping[str, Any] | None = None,
    ) -> None:
        self.base_url = _required("base_url", base_url).rstrip("/")
        self._api_key = _required("api_key", api_key)
        self.model = _required("model", model)
        if not timeout_s or timeout_s <= 0:
            raise ValueError("timeout_s must be > 0")
        if max_retries < 0:
            raise ValueError("max_retries must be >= 0")
        if backoff_base_s < 0 or backoff_max_s < 0:
            raise ValueError("backoff must be >= 0")
        self.max_retries = int(max_retries)
        self.backoff_base_s = float(backoff_base_s)
        self.backoff_max_s = float(backoff_max_s)
        self.pricing = pricing
        self.cache = cache
        self.recorder = recorder
        self.budget = budget
        self.json_mode = json_mode
        self.temperature = float(temperature)
        self.include_usage = include_usage
        self.extra_body = dict(extra_body or {})
        self._sleep = sleep
        headers = {"Authorization": f"Bearer {self._api_key}", "User-Agent": "code06-llmclient"}
        if app_url:
            headers["HTTP-Referer"] = app_url
        if app_title:
            headers["X-Title"] = app_title
        self._http = httpx.Client(
            timeout=httpx.Timeout(float(timeout_s)),
            transport=transport,
            proxy=proxy,
            headers=headers,
            trust_env=False,
        )

    def __repr__(self) -> str:
        return f"LLMClient(base_url={self.base_url!r}, model={self.model!r})"

    def __enter__(self) -> LLMClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        self._http.close()

    def _post(self, payload: dict[str, Any]) -> _Outcome:
        url = f"{self.base_url}/chat/completions"
        attempt = 0
        while True:
            response: httpx.Response | None = None
            retry_hint: float | None = None
            try:
                response = self._http.post(url, json=payload)
            except httpx.TimeoutException as exc:
                error = f"timeout: {type(exc).__name__}"
            except httpx.TransportError as exc:
                error = f"transport error: {type(exc).__name__}"
            else:
                status = response.status_code
                body_error = _error_obj(_body(response))
                if status < 400 and body_error is not None:
                    code = _error_code(body_error)
                    status = code if code is not None and code >= 400 else 502
                    retryable = status == 429 or status >= 500
                    error = _describe(status, response, body_error)
                    if not retryable:
                        return _Outcome(response=response, error=error)
                    retry_hint = _metadata_retry(body_error)
                elif status == 429 or status >= 500:
                    error = _describe(status, response, body_error)
                    retry_hint = _retry_after(response)
                elif status >= 400:
                    return _Outcome(response=response, error=_describe(status, response, body_error))
                else:
                    return _Outcome(response=response)
            if attempt >= self.max_retries:
                return _Outcome(response=response, error=error)
            backoff = min(self.backoff_base_s * (2**attempt), self.backoff_max_s)
            self._sleep(min(retry_hint, self.backoff_max_s) if retry_hint is not None else backoff)
            attempt += 1

    def _payload(self, messages: Sequence[Mapping[str, Any]], model: str, max_tokens: int, json_mode: bool) -> dict[str, Any]:
        payload: dict[str, Any] = {
            **self.extra_body,
            "model": model,
            "messages": list(messages),
            "max_tokens": max_tokens,
            "temperature": self.temperature,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        if self.include_usage:
            payload["usage"] = {"include": True}
        return payload

    def _record(self, record: CallRecord) -> None:
        if self.recorder is None:
            return
        try:
            self.recorder.record(record)
        except Exception:
            pass

    def _cache_get(self, key: str) -> Any | None:
        if self.cache is None:
            return None
        try:
            return self.cache.get(key)
        except Exception:
            return None

    def _cache_set(self, key: str, value: Any) -> None:
        if self.cache is None:
            return
        try:
            self.cache.set(key, value)
        except Exception:
            pass

    def chat_json(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        purpose: str,
        prompt_version: str,
        max_tokens: int,
        cache_inputs: Iterable[bytes | str] | None = None,
        model: str | None = None,
    ) -> ChatResult:
        if not isinstance(purpose, str) or not purpose:
            raise ValueError("purpose is required")
        if isinstance(max_tokens, bool) or not isinstance(max_tokens, int) or max_tokens <= 0:
            raise ValueError("max_tokens must be a positive int")
        if isinstance(messages, (str, bytes)) or not messages:
            raise ValueError("messages must be a non-empty list")
        use_model = model.strip() if isinstance(model, str) and model.strip() else self.model
        started = time.monotonic()
        key = cache_key(purpose, prompt_version, cache_inputs, use_model) if cache_inputs is not None else None
        image_count = count_images(messages)

        def finish(
            *,
            data: Any | None = None,
            text: str = "",
            usage: Usage = Usage(),
            cost: int = 0,
            cache_hit: bool = False,
            status: str,
            error: str | None = None,
            provider_cost: float | None = None,
        ) -> ChatResult:
            latency = int(round((time.monotonic() - started) * 1000))
            result = ChatResult(
                data=data,
                text=text,
                model=use_model,
                usage=usage,
                latency_ms=latency,
                cost_micro=cost,
                cache_hit=cache_hit,
                status=status,
                error=error,
                key=key,
                provider_cost=provider_cost,
            )
            self._record(
                CallRecord(
                    purpose=purpose,
                    model=use_model,
                    usage=usage,
                    cost_micro=cost,
                    latency_ms=latency,
                    cache_hit=cache_hit,
                    status=status,
                    error=error,
                    key=key,
                    provider_cost=provider_cost,
                    prompt_version=prompt_version,
                )
            )
            return result

        if key is not None:
            cached = self._cache_get(key)
            if cached is not None:
                return finish(data=cached, cache_hit=True, status=STATUS_OK)

        if self.budget is not None:
            try:
                self.budget.check(reserve_tokens=max_tokens)
            except BudgetExceeded as exc:
                return finish(status=STATUS_BUDGET_EXCEEDED, error=str(exc) or "budget exceeded")
            except Exception as exc:
                return finish(status=STATUS_BUDGET_EXCEEDED, error=f"budget check failed: {type(exc).__name__}")

        outcome = self._post(self._payload(messages, use_model, max_tokens, self.json_mode))
        if self.json_mode and outcome.response is not None and outcome.error and _is_format_rejection(outcome.response):
            outcome = self._post(self._payload(messages, use_model, max_tokens, False))

        if outcome.error is not None or outcome.response is None:
            if self.budget is not None:
                self.budget.consume(Usage(image_count=image_count))
            return finish(status=STATUS_ERROR, error=outcome.error or "no response", usage=Usage(image_count=image_count))

        try:
            body = outcome.response.json()
        except ValueError:
            body = None
        usage_raw = body.get("usage") if isinstance(body, Mapping) else None
        usage_raw = usage_raw if isinstance(usage_raw, Mapping) else {}
        usage = Usage(
            input_tokens=_int(usage_raw.get("prompt_tokens")),
            output_tokens=_int(usage_raw.get("completion_tokens")),
            image_count=image_count,
        )
        raw_cost = usage_raw.get("cost")
        provider_cost = float(raw_cost) if isinstance(raw_cost, (int, float)) and not isinstance(raw_cost, bool) else None
        cost = self.pricing.cost_micro(usage)
        if self.budget is not None:
            self.budget.consume(usage)

        choices = body.get("choices") if isinstance(body, Mapping) else None
        message = choices[0].get("message") if isinstance(choices, list) and choices and isinstance(choices[0], Mapping) else None
        if not isinstance(message, Mapping):
            return finish(
                status=STATUS_ERROR,
                error="malformed response: no choices[0].message",
                usage=usage,
                cost=cost,
                provider_cost=provider_cost,
            )
        text = _content_text(message.get("content"))
        try:
            data = parse_json(text)
        except ValueError as exc:
            return finish(
                text=text,
                status=STATUS_INVALID_JSON,
                error=str(exc),
                usage=usage,
                cost=cost,
                provider_cost=provider_cost,
            )
        if key is not None and data is not None:
            self._cache_set(key, data)
        return finish(data=data, text=text, status=STATUS_OK, usage=usage, cost=cost, provider_cost=provider_cost)


def make_client(base_url: str | None, api_key: str | None, model: str | None, **kwargs: Any) -> LLMClient | None:
    for value in (base_url, api_key, model):
        if not isinstance(value, str) or not value.strip():
            return None
    return LLMClient(base_url, api_key, model, **kwargs)
