from starlette.datastructures import UploadFile
import hashlib
import json

import httpx
from fastapi.testclient import TestClient

from app.config import MAX_IMAGE_BYTES
from app.main import app, detect_image_mime
from app.prompts import REPORT_SYSTEM
from tests.fakes import completion, install_transport, payload

client = TestClient(app)
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 8


def test_magic_bytes():
    assert detect_image_mime(PNG) == "image/png"
    assert detect_image_mime(b"\xff\xd8\xff\xe0\x00") == "image/jpeg"
    assert detect_image_mime(b"RIFF" + b"\x00\x00\x00\x00" + b"WEBP" + b"xx") == "image/webp"
    assert detect_image_mime(b"GIF89a") is None
    assert detect_image_mime(b"") is None


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"ok", "llm"}
    assert body["ok"] is True
    assert body["llm"] is True


def test_extract_415():
    response = client.post("/api/extract", files={"file": ("note.txt", b"not an image", "text/plain")})
    assert response.status_code == 415
    spoofed = client.post("/api/extract", files={"file": ("a.png", b"not really", "image/png")})
    assert spoofed.status_code == 415


def test_extract_413():
    blob = b"\x89PNG\r\n\x1a\n" + b"0" * MAX_IMAGE_BYTES
    response = client.post("/api/extract", files={"file": ("big.png", blob, "image/png")})
    assert response.status_code == 413


def test_extract_200(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        assert payload(request)["messages"][0]["content"]
        return completion(
            json.dumps(
                {
                    "messages": [
                        {
                            "timestamp": "Dec 2, 10:02 PM",
                            "sender": "them",
                            "text": "hi",
                            "category": "none",
                            "severity": 1,
                        }
                    ],
                    "summary": "",
                }
            )
        )

    install_transport(monkeypatch, handler, models="route-model")
    response = client.post("/api/extract", files={"file": ("shot.png", PNG, "image/png")})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["model"] == "route-model"
    assert body["image_id"] == hashlib.sha256(PNG).hexdigest()
    assert body["messages"][0]["text"] == "hi"


def test_timeline_route():
    response = client.post(
        "/api/timeline",
        json={
            "default_year": 2026,
            "entries": [
                {
                    "key": "1",
                    "image_id": "img",
                    "image_index": 0,
                    "message_index": 0,
                    "account": "mike.r",
                    "platform": "Chat app",
                    "timestamp_raw": "Dec 2, 10:02 PM",
                    "timestamp_override": None,
                    "sender": "them",
                    "text": "hello",
                    "category": "threat",
                    "severity": 4,
                    "include": True,
                }
            ],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["entries"][0]["timestamp_iso"] == "2026-12-02T22:02"
    assert body["entries"][0]["log_id"] == "R-001"
    assert body["entries"][0]["reference_date"] is None
    assert body["entries"][0]["year_assumed"] is True
    assert body["entries"][0]["linked_to"] == ""
    assert body["accounts"][0]["linked_to"] == ""
    assert body["total"] == 1


def test_timeline_reference_date():
    response = client.post(
        "/api/timeline",
        json={
            "default_year": 2026,
            "entries": [
                {
                    "key": "1",
                    "image_id": "img",
                    "image_index": 0,
                    "message_index": 0,
                    "account": "mike.r",
                    "platform": "Chat app",
                    "timestamp_raw": "Yesterday 9:14 PM",
                    "timestamp_override": None,
                    "reference_date": "2026-12-11",
                    "sender": "them",
                    "text": "hello",
                    "category": "threat",
                    "severity": 4,
                    "include": True,
                },
                {
                    "key": "2",
                    "image_id": "img",
                    "image_index": 0,
                    "message_index": 1,
                    "account": "mike.r",
                    "platform": "Chat app",
                    "timestamp_raw": "10:20 PM",
                    "reference_date": "2026-12-11",
                    "sender": "them",
                    "text": "later",
                    "category": "threat",
                    "severity": 4,
                    "include": True,
                },
            ],
        },
    )
    assert response.status_code == 200
    body = response.json()
    first, second = body["entries"]
    assert first["timestamp_iso"] == "2026-12-10T21:14"
    assert first["timestamp_inferred"] is True
    assert first["needs_review"] is False
    assert first["reference_date"] == "2026-12-11"
    assert first["year_assumed"] is False
    assert second["timestamp_iso"] == "2026-12-10T22:20"
    assert second["timestamp_inferred"] is True
    assert second["year_assumed"] is False
    assert second["reference_date"] == "2026-12-11"


def test_report_route_and_validation(monkeypatch):
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(payload(request))
        return completion(
            json.dumps(
                {
                    "title": "Title",
                    "summary": "Sum [R-001]",
                    "pattern": "Pat",
                    "request": "Req",
                }
            )
        )

    install_transport(monkeypatch, handler, models="report-model")
    too_long = client.post(
        "/api/report",
        json={"recipient": "police", "entries": [], "reporter_note": "a" * 1001},
    )
    assert too_long.status_code == 422
    bad = client.post("/api/report", json={"recipient": "friend", "entries": []})
    assert bad.status_code == 422
    response = client.post(
        "/api/report",
        json={
            "recipient": "police",
            "reporter_note": "NOTE-XYZ-77",
            "entries": [
                {
                    "log_id": "R-001",
                    "timestamp_iso": "2026-12-02T22:02",
                    "account": "mike.r",
                    "sender": "them",
                    "text": "go away",
                    "category": "threat",
                    "severity": 4,
                    "include": True,
                    "duplicate_of": None,
                }
            ],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["model"] == "report-model"
    assert body["recipient"] == "police"
    assert body["cited_ids_unknown"] == []
    assert body["attribution_warnings"] == []
    assert seen[0]["messages"][0]["content"] == REPORT_SYSTEM
    assert "NOTE-XYZ-77" in seen[0]["messages"][1]["content"][0]["text"]
    assert seen[0]["model"] == "report-model"


def _report_entry(**overrides):
    base = {
        "log_id": "R-001",
        "timestamp_iso": "2026-12-02T22:02",
        "timestamp_raw": "Yesterday 9:14 PM",
        "account": "xx.lucas.xx",
        "sender": "them",
        "text": "answer me",
        "category": "threat",
        "severity": 4,
        "include": True,
        "duplicate_of": None,
    }
    base.update(overrides)
    return base


def test_report_409_when_a_date_is_unconfirmed(monkeypatch):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(payload(request))
        raise AssertionError("model should not be called")

    install_transport(monkeypatch, handler, models="report-model")
    blocked = client.post("/api/report", json={"recipient": "police", "entries": [_report_entry(timestamp_iso=None)]})
    assert blocked.status_code == 409
    assert blocked.json() == {"detail": "Some lines have no confirmed date."}
    blank = client.post("/api/report", json={"recipient": "police", "entries": [_report_entry(timestamp_iso="")]})
    assert blank.status_code == 409
    mixed = client.post(
        "/api/report",
        json={
            "recipient": "police",
            "entries": [
                _report_entry(log_id="R-001"),
                _report_entry(log_id="R-002", timestamp_iso=None, account="mike.r", text="later"),
            ],
        },
    )
    assert mixed.status_code == 409
    assert mixed.json()["detail"] == "Some lines have no confirmed date."
    assert calls == []


def test_report_409_ignores_duplicates_and_excluded_rows(monkeypatch):
    def handler(_request: httpx.Request) -> httpx.Response:
        return completion(
            json.dumps({"title": "T", "summary": "S", "pattern": "P", "request": "R"})
        )

    install_transport(monkeypatch, handler, models="report-model")
    response = client.post(
        "/api/report",
        json={
            "recipient": "police",
            "entries": [
                _report_entry(),
                _report_entry(log_id=None, timestamp_iso=None, duplicate_of="R-001", text="copy"),
                _report_entry(log_id=None, timestamp_iso=None, include=False, text="hidden"),
            ],
        },
    )
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_confirmed_undated_rows_do_not_send_the_raw_timestamp(monkeypatch):
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(payload(request))
        return completion(
            json.dumps({"title": "T", "summary": "S", "pattern": "P", "request": "R"})
        )

    install_transport(monkeypatch, handler, models="report-model")
    response = client.post(
        "/api/report",
        json={
            "recipient": "police",
            "undated_confirmed": True,
            "entries": [_report_entry(timestamp_iso=None)],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["attribution_warnings"] == []
    text = seen[0]["messages"][1]["content"][0]["text"]
    assert "Yesterday" not in text
    assert "date not confirmed" in text
    assert '"from": "xx.lucas.xx"' in text
    assert "timestamp_raw" not in text


def test_upload_up_to_the_limit_stays_in_memory(monkeypatch):
    seen = {}
    original = UploadFile.read

    async def read(self, size=-1):
        seen["rolled"] = self.file._rolled
        return await original(self, size)

    monkeypatch.setattr(UploadFile, "read", read)
    response = client.post("/api/extract", files={"file": ("a.txt", b"x" * (9 * 1024 * 1024), "image/png")})
    assert response.status_code == 415
    assert seen["rolled"] is False
