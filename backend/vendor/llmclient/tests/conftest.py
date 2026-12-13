import json
from collections.abc import Callable

import httpx
import pytest

from llmclient import CallRecord, LLMClient

API_KEY = "sk-SECRET-key-value-123"
BASE_URL = "https://llm.example.test/v1"


def completion(content="{\"ok\": true}", usage=None, status=200, headers=None) -> httpx.Response:
    body = {"choices": [{"message": {"role": "assistant", "content": content}}]}
    if usage is not False:
        body["usage"] = usage if usage is not None else {"prompt_tokens": 100, "completion_tokens": 20}
    return httpx.Response(status, json=body, headers=headers)


class ListRecorder:
    def __init__(self) -> None:
        self.records: list[CallRecord] = []

    def record(self, record: CallRecord) -> None:
        self.records.append(record)


class Recorder:
    def __init__(self, responses: list | Callable[[httpx.Request], httpx.Response]) -> None:
        self.requests: list[httpx.Request] = []
        self.sleeps: list[float] = []
        self._responses = responses

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if callable(self._responses):
            return self._responses(request)
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    def payload(self, index: int = 0) -> dict:
        return json.loads(self.requests[index].content)

    def client(self, **kwargs) -> LLMClient:
        kwargs.setdefault("sleep", self.sleeps.append)
        return LLMClient(
            kwargs.pop("base_url", BASE_URL),
            kwargs.pop("api_key", API_KEY),
            kwargs.pop("model", "test-model"),
            transport=httpx.MockTransport(self.handler),
            **kwargs,
        )


@pytest.fixture
def recorder_factory():
    return Recorder
