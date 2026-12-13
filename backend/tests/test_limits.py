import json

import httpx
from fastapi.testclient import TestClient

from app.limits import DailyLimiter
from app.main import app
from tests.fakes import completion, install_transport

client = TestClient(app)
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 8


def _extract(ip="203.0.113.1", data=PNG):
    return client.post("/api/extract", files={"file": ("a.png", data, "image/png")}, headers={"X-Real-IP": ip})


def _model(monkeypatch, calls):
    def handler(_request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return completion(json.dumps({"messages": []}))

    install_transport(monkeypatch, handler)


def test_extract_limit_per_client(monkeypatch):
    calls = []
    _model(monkeypatch, calls)
    monkeypatch.setenv("TRUST_PROXY", "1")
    monkeypatch.setenv("EXTRACT_PER_CLIENT_DAY", "2")
    assert [_extract().status_code for _ in range(3)] == [200, 200, 429]
    assert _extract("203.0.113.2").status_code == 200
    assert len(calls) == 3


def test_extract_limit_total(monkeypatch):
    _model(monkeypatch, [])
    monkeypatch.setenv("TRUST_PROXY", "1")
    monkeypatch.setenv("EXTRACT_TOTAL_DAY", "2")
    assert [_extract(f"203.0.113.{n}").status_code for n in range(3)] == [200, 200, 429]


def test_header_ignored_without_trusted_proxy(monkeypatch):
    _model(monkeypatch, [])
    monkeypatch.setenv("EXTRACT_PER_CLIENT_DAY", "1")
    assert [_extract(f"203.0.113.{n}").status_code for n in range(2)] == [200, 429]


def test_ipv6_addresses_in_one_network_share_a_limit(monkeypatch):
    _model(monkeypatch, [])
    monkeypatch.setenv("TRUST_PROXY", "1")
    monkeypatch.setenv("EXTRACT_PER_CLIENT_DAY", "1")
    assert _extract("2001:db8::1").status_code == 200
    assert _extract("2001:db8::2").status_code == 429


def test_rejected_file_does_not_use_the_limit(monkeypatch):
    _model(monkeypatch, [])
    monkeypatch.setenv("EXTRACT_PER_CLIENT_DAY", "1")
    assert _extract(data=b"not an image").status_code == 415
    assert _extract().status_code == 200


def test_report_over_limit_uses_template(monkeypatch):
    calls = []

    def handler(_request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return completion(json.dumps({"title": "t", "summary": "s", "pattern": "p", "request": "r"}))

    install_transport(monkeypatch, handler)
    monkeypatch.setenv("REPORT_PER_CLIENT_DAY", "1")
    body = {
        "recipient": "platform",
        "entries": [
            {"log_id": "R-001", "timestamp_iso": "2026-12-02T22:02", "account": "a.demo", "sender": "them", "text": "hi"}
        ],
    }
    first = client.post("/api/report", json=body).json()
    used = len(calls)
    second = client.post("/api/report", json=body).json()
    assert first["status"] == "ok"
    assert second["status"] == "fallback"
    assert len(calls) == used


def test_counts_reset_on_a_new_day():
    now = [0.0]
    limiter = DailyLimiter(clock=lambda: now[0])
    assert limiter.take("extract", "a", 1, 0)
    assert not limiter.take("extract", "a", 1, 0)
    now[0] = 86400.0
    assert limiter.take("extract", "a", 1, 0)
