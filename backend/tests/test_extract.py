import hashlib
import json

import httpx

from app.extract import extract_image
from app.prompts import EXTRACT_SYSTEM, EXTRACT_TASK
from tests.fakes import completion, install_transport, payload


PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 8


def test_fenced_json_is_normalised(monkeypatch):
    seen = []
    body = {
        "summary": "noted",
        "messages": [
            {
                "timestamp": "Dec 2, 10:02 PM",
                "sender": "You",
                "text": "hi",
                "category": "Insult",
                "severity": 9,
            },
            {"timestamp": "", "sender": "Alex", "text": "  ", "category": "threat", "severity": 2},
            {"timestamp": "later", "sender": "Alex", "text": "stop", "category": "spam", "severity": 0},
            {"timestamp": "t2", "sender": " ", "text": "where are you", "category": "stalking", "severity": 3},
            {"timestamp": "t3", "sender": "OWNER", "text": "no", "category": "threat", "severity": "4"},
        ],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(payload(request))
        return completion("```json\n" + json.dumps(body) + "\n```")

    install_transport(monkeypatch, handler)
    result = extract_image(PNG, "image/png")
    assert result["status"] == "ok"
    assert result["error"] is None
    assert result["model"] == "google/gemma-4-26b-a4b-it"
    assert result["image_id"] == hashlib.sha256(PNG).hexdigest()
    assert result["summary"] == "noted"
    assert result["messages"] == [
        {
            "timestamp_raw": "Dec 2, 10:02 PM",
            "sender": "me",
            "text": "hi",
            "category": "insult",
            "severity": 5,
        },
        {"timestamp_raw": "later", "sender": "Alex", "text": "stop", "category": "none", "severity": 1},
        {
            "timestamp_raw": "t2",
            "sender": "them",
            "text": "where are you",
            "category": "stalking",
            "severity": 3,
        },
        {"timestamp_raw": "t3", "sender": "me", "text": "no", "category": "threat", "severity": 4},
    ]
    sent = seen[0]
    assert sent["messages"][0]["content"] == EXTRACT_SYSTEM
    assert sent["messages"][1]["content"][0]["text"] == EXTRACT_TASK
    assert sent["messages"][1]["content"][1]["type"] == "image_url"
    assert sent["messages"][1]["content"][1]["image_url"]["url"].startswith("data:image/png;base64,")
    assert sent["max_tokens"] == 4000
    assert sent["temperature"] == 0
    assert sent["usage"] == {"include": True}


def test_model_fallback(monkeypatch):
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = payload(request)
        seen.append(body)
        if body["model"] == "first-model":
            if handler.mode == "json":
                return completion("this is not json")
            if handler.mode == "shape":
                return completion(json.dumps({"summary": "x"}))
            return httpx.Response(500, text="sk-test-not-real http://llm.test/v1 down")
        return completion(
            json.dumps(
                {
                    "messages": [
                        {"timestamp": "t", "sender": "Sam", "text": "hi", "category": "none", "severity": 1}
                    ],
                    "summary": "s",
                }
            )
        )

    handler.mode = "http"
    install_transport(monkeypatch, handler, models="first-model,second-model")
    result = extract_image(PNG, "image/png")
    assert result["status"] == "ok"
    assert result["model"] == "second-model"
    assert [item["model"] for item in seen].count("first-model") == 3
    assert seen[-1]["model"] == "second-model"
    assert all(item["max_tokens"] == 4000 for item in seen)

    seen.clear()
    handler.mode = "json"
    install_transport(monkeypatch, handler, models="first-model,second-model")
    result = extract_image(PNG, "image/png")
    assert result["model"] == "second-model"
    assert [item["model"] for item in seen].count("first-model") == 1

    seen.clear()
    handler.mode = "shape"
    install_transport(monkeypatch, handler, models="first-model,second-model")
    result = extract_image(PNG, "image/png")
    assert result["model"] == "second-model"
    assert result["messages"][0]["sender"] == "Sam"


def test_muse_max_tokens(monkeypatch):
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(payload(request))
        return completion(json.dumps({"messages": [], "summary": ""}))

    install_transport(monkeypatch, handler, models="meta/muse-ember-1.1:free")
    result = extract_image(PNG, "image/png")
    assert result["status"] == "ok"
    assert result["model"] == "meta/muse-ember-1.1:free"
    assert seen[0]["max_tokens"] == 8000


def test_all_models_fail_hides_key_and_url(monkeypatch):
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="sk-test-not-real http://llm.test/v1/chat/completions")

    install_transport(monkeypatch, handler, models="first-model,second-model")
    result = extract_image(PNG, "image/png")
    assert result["status"] == "failed"
    assert result["model"] is None
    assert result["messages"] == []
    assert result["summary"] == ""
    encoded = json.dumps(result)
    assert "sk-test-not-real" not in encoded
    assert "http://" not in encoded
    assert "llm.test" not in encoded
    assert "chat/completions" not in encoded
    assert result["error"]
    assert len(result["error"]) < 180
