import json

import httpx
from llmclient import make_client

from app.llm import set_client_factory


def completion(content: str) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "choices": [{"message": {"role": "assistant", "content": content}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "cost": 0},
        },
    )


def install_transport(monkeypatch, handler, models: str | None = None) -> None:
    if models is not None:
        monkeypatch.setenv("LLM_MODELS", models)
    transport = httpx.MockTransport(handler)

    def factory(base_url, api_key, model, **kwargs):
        kwargs["transport"] = transport
        kwargs["sleep"] = lambda _seconds: None
        return make_client(base_url, api_key, model, **kwargs)

    set_client_factory(factory)


def payload(request: httpx.Request) -> dict:
    return json.loads(request.content)
