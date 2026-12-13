import httpx
import pytest

from llmclient import BudgetGuard, LLMClient, MemoryCache, Pricing, Usage, cache_key, image_part, make_client, system_message, user_message

from conftest import API_KEY, BASE_URL, ListRecorder, Recorder, completion

MESSAGES = [system_message("judge"), user_message("which frame?")]


def call(client: LLMClient, messages=None, **kwargs):
    kwargs.setdefault("purpose", "match")
    kwargs.setdefault("prompt_version", "v1")
    kwargs.setdefault("max_tokens", 300)
    return client.chat_json(messages or MESSAGES, **kwargs)


def test_success_request_shape() -> None:
    rec = Recorder([completion('{"frame_id": "1:2", "confidence": 0.9}')])
    with rec.client() as client:
        result = call(client)
    assert result.status == "ok" and result.ok
    assert result.data == {"frame_id": "1:2", "confidence": 0.9}
    assert result.text == '{"frame_id": "1:2", "confidence": 0.9}'
    assert result.model == "test-model"
    assert result.cache_hit is False and result.error is None and result.key is None
    assert result.provider_cost is None
    request = rec.requests[0]
    assert str(request.url) == f"{BASE_URL}/chat/completions"
    assert request.method == "POST"
    assert request.headers["authorization"] == f"Bearer {API_KEY}"
    assert "http-referer" not in request.headers and "x-title" not in request.headers
    payload = rec.payload()
    assert payload == {
        "model": "test-model",
        "messages": MESSAGES,
        "max_tokens": 300,
        "temperature": 0.0,
        "response_format": {"type": "json_object"},
    }
    assert API_KEY not in repr(client)


def test_trailing_slash_and_model_override() -> None:
    rec = Recorder([completion()])
    client = rec.client(base_url=BASE_URL + "/")
    result = call(client, model="other-model")
    assert rec.requests[0].url.path == "/v1/chat/completions"
    assert rec.payload()["model"] == "other-model"
    assert result.model == "other-model"


def test_json_mode_off() -> None:
    rec = Recorder([completion('```json\n{"a": 1}\n```')])
    result = call(rec.client(json_mode=False))
    assert "response_format" not in rec.payload()
    assert result.data == {"a": 1}


@pytest.mark.parametrize(
    "body",
    [
        {"error": {"message": "response_format is not supported by this model"}},
        {"error": {"message": "Invalid parameter: 'json_object' unsupported"}},
    ],
)
def test_response_format_rejected_fallback(body) -> None:
    rec = Recorder([
        httpx.Response(400, json=body),
        completion('Sure, here it is: {"frame_id": null, "confidence": 0.8} done'),
    ])
    records = ListRecorder()
    result = call(rec.client(recorder=records))
    assert len(rec.requests) == 2
    assert "response_format" in rec.payload(0)
    assert "response_format" not in rec.payload(1)
    assert result.status == "ok"
    assert result.data == {"frame_id": None, "confidence": 0.8}
    assert len(records.records) == 1
    assert rec.sleeps == []


def test_plain_400_not_retried_or_fallback() -> None:
    rec = Recorder([httpx.Response(400, json={"error": {"message": "bad messages"}})])
    result = call(rec.client())
    assert len(rec.requests) == 1
    assert result.status == "error"
    assert result.error.startswith("http 400")
    assert API_KEY not in result.error


@pytest.mark.parametrize("status", [401, 403, 404, 422])
def test_4xx_not_retried(status) -> None:
    rec = Recorder([httpx.Response(status, json={"error": "nope"})])
    result = call(rec.client())
    assert len(rec.requests) == 1
    assert rec.sleeps == []
    assert result.status == "error" and f"http {status}" in result.error


def test_retry_429_and_5xx_with_backoff() -> None:
    rec = Recorder([
        httpx.Response(429, json={}),
        httpx.Response(500, text="oops"),
        httpx.Response(503, text="busy"),
        completion(),
    ])
    result = call(rec.client(max_retries=3, backoff_base_s=0.5, backoff_max_s=8))
    assert result.status == "ok"
    assert len(rec.requests) == 4
    assert rec.sleeps == [0.5, 1.0, 2.0]


def test_backoff_capped() -> None:
    rec = Recorder([httpx.Response(502)] * 5 + [completion()])
    result = call(rec.client(max_retries=5, backoff_base_s=1, backoff_max_s=3))
    assert result.ok
    assert rec.sleeps == [1, 2, 3, 3, 3]


def test_retry_after_respected_within_cap() -> None:
    rec = Recorder([
        httpx.Response(429, headers={"Retry-After": "2"}),
        httpx.Response(429, headers={"Retry-After": "120"}),
        httpx.Response(429, headers={"Retry-After": "Wed, 21 Oct 2015 07:28:00 GMT"}),
        completion(),
    ])
    result = call(rec.client(backoff_max_s=8))
    assert result.ok
    assert rec.sleeps == [2.0, 8.0, 0.0]


def test_retries_exhausted() -> None:
    rec = Recorder([httpx.Response(500, text="down")] * 3)
    records = ListRecorder()
    result = call(rec.client(max_retries=2, recorder=records))
    assert len(rec.requests) == 3
    assert len(rec.sleeps) == 2
    assert result.status == "error"
    assert result.error.startswith("http 500")
    assert result.data is None
    assert len(records.records) == 1 and records.records[0].status == "error"


def test_timeout_and_connect_errors_retried() -> None:
    rec = Recorder([
        httpx.ReadTimeout("slow"),
        httpx.ConnectError("refused"),
        completion(),
    ])
    result = call(rec.client())
    assert result.ok
    assert len(rec.sleeps) == 2


def test_timeout_exhausted() -> None:
    rec = Recorder([httpx.ReadTimeout("slow")] * 2)
    result = call(rec.client(max_retries=1))
    assert result.status == "error"
    assert result.error.startswith("timeout")


def test_timeout_configured() -> None:
    client = Recorder([]).client(timeout_s=12.5)
    assert client._http.timeout == httpx.Timeout(12.5)


def test_usage_and_cost() -> None:
    images = [image_part(b"a"), image_part(b"b"), image_part(b"c")]
    messages = [system_message("s"), user_message("compare", *images)]
    rec = Recorder([completion(usage={"prompt_tokens": 1000, "completion_tokens": 50})])
    pricing = Pricing(input_per_mtok=1400, output_per_mtok=7000, per_image=1)
    result = call(rec.client(pricing=pricing), messages=messages)
    assert result.usage == Usage(1000, 50, 3)
    assert result.cost_micro == 1000 * 1400 + 50 * 7000 + 3_000_000
    sent = rec.payload()["messages"][1]["content"]
    assert sent[1]["image_url"]["url"].startswith("data:image/webp;base64,")
    assert result.latency_ms >= 0


def test_missing_usage_is_zero() -> None:
    rec = Recorder([completion(usage=False)])
    result = call(rec.client(pricing=Pricing(input_per_mtok=10)))
    assert result.usage == Usage(0, 0, 0)
    assert result.cost_micro == 0


def test_invalid_json() -> None:
    rec = Recorder([completion("I cannot decide.")])
    cache = MemoryCache()
    result = call(rec.client(cache=cache), cache_inputs=[b"x"])
    assert result.status == "invalid_json"
    assert result.data is None
    assert result.text == "I cannot decide."
    assert result.usage.input_tokens == 100
    assert len(cache) == 0


def test_malformed_body() -> None:
    rec = Recorder([httpx.Response(200, json={"nothing": True})])
    result = call(rec.client())
    assert result.status == "error"
    assert "choices" in result.error


def test_content_parts_list() -> None:
    rec = Recorder([completion([{"type": "text", "text": '{"a":'}, {"type": "text", "text": " 2}"}])])
    assert call(rec.client()).data == {"a": 2}


def test_cache_hit_skips_http() -> None:
    rec = Recorder([completion('{"v": 1}')])
    cache = MemoryCache()
    records = ListRecorder()
    budget = BudgetGuard(max_calls=5)
    client = rec.client(cache=cache, recorder=records, budget=budget, pricing=Pricing(input_per_mtok=1))
    first = call(client, cache_inputs=[b"img", "txt"])
    second = call(client, cache_inputs=[b"img", "txt"])
    assert len(rec.requests) == 1
    assert first.cache_hit is False and first.cost_micro == 100
    assert second.cache_hit is True and second.status == "ok"
    assert second.data == {"v": 1}
    assert second.cost_micro == 0 and second.usage == Usage()
    expected = cache_key("match", "v1", [b"img", "txt"], "test-model")
    assert first.key == second.key == expected
    assert cache.get(expected) == {"v": 1}
    assert budget.calls == 1
    assert [r.cache_hit for r in records.records] == [False, True]


def test_cache_key_includes_model_and_version() -> None:
    rec = Recorder(lambda request: completion('{"v": 1}'))
    client = rec.client(cache=MemoryCache())
    call(client, cache_inputs=[b"a"])
    call(client, cache_inputs=[b"a"], model="other")
    call(client, cache_inputs=[b"a"], prompt_version="v2")
    call(client, cache_inputs=[b"a"])
    assert len(rec.requests) == 3


def test_no_cache_inputs_no_cache() -> None:
    rec = Recorder(lambda request: completion())
    cache = MemoryCache()
    client = rec.client(cache=cache)
    call(client)
    call(client)
    assert len(rec.requests) == 2 and len(cache) == 0


def test_errors_not_cached() -> None:
    rec = Recorder([httpx.Response(400, json={}), completion('{"v": 2}')])
    cache = MemoryCache()
    client = rec.client(cache=cache)
    assert call(client, cache_inputs=["k"]).status == "error"
    assert len(cache) == 0
    assert call(client, cache_inputs=["k"]).data == {"v": 2}


def test_broken_cache_and_recorder_do_not_raise() -> None:
    class Broken:
        def get(self, key):
            raise RuntimeError("db down")

        def set(self, key, value):
            raise RuntimeError("db down")

        def record(self, record):
            raise RuntimeError("db down")

    rec = Recorder([completion()])
    result = call(rec.client(cache=Broken(), recorder=Broken()), cache_inputs=["x"])
    assert result.ok


def test_recorder_one_per_call() -> None:
    rec = Recorder([
        httpx.Response(500),
        completion('{"a": 1}', usage={"prompt_tokens": 7, "completion_tokens": 3}),
        httpx.Response(404),
        completion("nope"),
    ])
    records = ListRecorder()
    client = rec.client(recorder=records, budget=BudgetGuard(max_calls=3), pricing=Pricing(output_per_mtok=1))
    results = [call(client, purpose=p) for p in ("match", "locate", "flow_judge")]
    results.append(call(client, purpose="match"))
    assert [r.status for r in results] == ["ok", "error", "invalid_json", "budget_exceeded"]
    assert len(records.records) == 4
    first = records.records[0]
    assert first.purpose == "match" and first.model == "test-model"
    assert first.usage == Usage(7, 3, 0) and first.cost_micro == 3
    assert first.prompt_version == "v1"
    assert [r.purpose for r in records.records] == ["match", "locate", "flow_judge", "match"]
    assert records.records[3].status == "budget_exceeded"


def test_budget_call_limit() -> None:
    rec = Recorder(lambda request: completion())
    budget = BudgetGuard(max_calls=2)
    client = rec.client(budget=budget)
    statuses = [call(client).status for _ in range(3)]
    assert statuses == ["ok", "ok", "budget_exceeded"]
    assert len(rec.requests) == 2
    assert budget.calls == 2 and budget.tokens == 240


def test_budget_token_limit_reserves_max_tokens() -> None:
    rec = Recorder(lambda request: completion(usage={"prompt_tokens": 500, "completion_tokens": 100}))
    budget = BudgetGuard(max_tokens=1000)
    client = rec.client(budget=budget)
    assert call(client, max_tokens=300).ok
    result = call(client, max_tokens=500)
    assert result.status == "budget_exceeded"
    assert "token" in result.error
    assert result.cost_micro == 0 and result.usage == Usage()
    assert len(rec.requests) == 1


def test_budget_allow_callback() -> None:
    rec = Recorder([])
    state = {"allowed": False}
    result = call(rec.client(budget=BudgetGuard(allow=lambda: state["allowed"])))
    assert result.status == "budget_exceeded"
    assert rec.requests == []


def test_budget_allow_raising_is_budget_exceeded() -> None:
    def boom() -> bool:
        raise RuntimeError("db")

    result = call(Recorder([]).client(budget=BudgetGuard(allow=boom)))
    assert result.status == "budget_exceeded"


def test_make_client_none_when_missing() -> None:
    assert make_client("", "k", "m") is None
    assert make_client(BASE_URL, None, "m") is None
    assert make_client(BASE_URL, "k", "  ") is None
    client = make_client(BASE_URL, "k", "m", timeout_s=5, app_title="Parity")
    assert isinstance(client, LLMClient)
    client.close()


def test_invalid_args() -> None:
    with pytest.raises(ValueError):
        LLMClient("", "k", "m")
    with pytest.raises(ValueError):
        LLMClient(BASE_URL, "k", "m", timeout_s=0)
    client = Recorder([]).client()
    with pytest.raises(ValueError):
        call(client, max_tokens=0)
    with pytest.raises(ValueError):
        call(client, purpose="")
    with pytest.raises(ValueError):
        client.chat_json([], purpose="match", prompt_version="v1", max_tokens=10)


def test_openrouter_headers_and_cost() -> None:
    rec = Recorder([completion(usage={"prompt_tokens": 10, "completion_tokens": 5, "cost": 0.00042})])
    records = ListRecorder()
    client = rec.client(
        base_url="https://openrouter.ai/api/v1",
        model="anthropic/claude-haiku-5.5",
        app_url="https://parity.example",
        app_title="Parity",
        include_usage=True,
        recorder=records,
    )
    result = call(client)
    request = rec.requests[0]
    assert request.headers["http-referer"] == "https://parity.example"
    assert request.headers["x-title"] == "Parity"
    assert rec.payload()["usage"] == {"include": True}
    assert result.provider_cost == pytest.approx(0.00042)
    assert records.records[0].provider_cost == pytest.approx(0.00042)
    assert result.usage == Usage(10, 5, 0)


@pytest.mark.parametrize("cost", [None, "0.1", True])
def test_provider_cost_ignored_when_not_number(cost) -> None:
    usage = {"prompt_tokens": 1, "completion_tokens": 1}
    if cost is not None:
        usage["cost"] = cost
    rec = Recorder([completion(usage=usage)])
    result = call(rec.client())
    assert result.provider_cost is None
    assert "usage" not in rec.payload()


def upstream_429(metadata_extra=None, status=429, headers=None):
    metadata = {"limit_source": "upstream_provider_shared_pool", "provider_name": "X"}
    metadata.update(metadata_extra or {})
    return httpx.Response(
        status,
        json={"error": {"code": 429, "message": "Provider returned error", "metadata": metadata}},
        headers=headers,
    )


def test_upstream_rate_limit_exhausted_labelled() -> None:
    rec = Recorder([upstream_429()] * 3)
    result = call(rec.client(max_retries=2, backoff_base_s=1, backoff_max_s=10))
    assert result.status == "error"
    assert result.error.startswith("rate_limited:upstream")
    assert rec.sleeps == [1, 2]


def test_plain_rate_limit_label() -> None:
    rec = Recorder([httpx.Response(429, json={"error": {"message": "slow down"}})])
    result = call(rec.client(max_retries=0))
    assert result.error.startswith("rate_limited: http 429")


def test_retry_hint_from_body_metadata() -> None:
    rec = Recorder([
        upstream_429({"retry_after": 3}),
        upstream_429({"retry_after_ms": 1500}),
        upstream_429({"headers": {"Retry-After": "30"}}),
        upstream_429({"retry_after": 2}, headers={"Retry-After": "1"}),
        completion(),
    ])
    result = call(rec.client(max_retries=4, backoff_max_s=8))
    assert result.ok
    assert rec.sleeps == [3.0, 1.5, 8.0, 1.0]


def test_http_200_with_error_body_retried() -> None:
    rec = Recorder([
        upstream_429(status=200),
        httpx.Response(200, json={"error": {"code": 502, "message": "upstream died"}}),
        completion('{"a": 1}'),
    ])
    records = ListRecorder()
    result = call(rec.client(recorder=records, backoff_base_s=0.5))
    assert result.ok and result.data == {"a": 1}
    assert rec.sleeps == [0.5, 1.0]
    assert len(records.records) == 1


def test_http_200_error_body_exhausted() -> None:
    rec = Recorder([upstream_429(status=200)] * 2)
    result = call(rec.client(max_retries=1))
    assert result.status == "error"
    assert result.error.startswith("rate_limited:upstream")


def test_http_200_error_body_non_retryable() -> None:
    rec = Recorder([httpx.Response(200, json={"error": {"code": 401, "message": "No auth"}})])
    result = call(rec.client())
    assert len(rec.requests) == 1
    assert result.status == "error" and result.error.startswith("http 401")


def test_http_200_error_body_format_rejection_falls_back() -> None:
    rec = Recorder([
        httpx.Response(200, json={"error": {"code": 400, "message": "response_format not supported"}}),
        completion('```json\n{"a": 3}\n```'),
    ])
    result = call(rec.client())
    assert result.data == {"a": 3}
    assert "response_format" not in rec.payload(1)


def test_openai_official_defaults() -> None:
    rec = Recorder([completion(usage={"prompt_tokens": 3, "completion_tokens": 2, "total_tokens": 5})])
    client = rec.client(base_url="https://api.openai.com/v1", model="gpt-4o-mini")
    result = call(client)
    request = rec.requests[0]
    assert str(request.url) == "https://api.openai.com/v1/chat/completions"
    assert "http-referer" not in request.headers and "x-title" not in request.headers
    assert set(rec.payload()) == {"model", "messages", "max_tokens", "temperature", "response_format"}
    assert result.ok and result.provider_cost is None
    assert result.usage == Usage(3, 2, 0)


def test_proxy_argument_builds_client() -> None:
    client = LLMClient(BASE_URL, "k", "m", proxy="http://egress-proxy:3128")
    assert client._http._mounts
    client.close()


def test_extra_body_merged_without_overriding_core_fields() -> None:
    rec = Recorder([completion()])
    call(rec.client(extra_body={"reasoning": {"enabled": False}, "model": "ignored", "max_tokens": 1}))
    payload = rec.payload()
    assert payload["reasoning"] == {"enabled": False}
    assert payload["model"] == "test-model"
    assert payload["max_tokens"] == 300
