from __future__ import annotations

import hashlib
from typing import Any

from llmclient import image_part, system_message, text_part, user_message

from app.llm import run_chain
from app.prompts import EXTRACT_PROMPT_VERSION, EXTRACT_SYSTEM, EXTRACT_TASK

_CATEGORIES = {"insult", "threat", "stalking", "unwanted_contact", "none"}
_ME = {"me", "user", "you", "self", "owner"}
_THEM = {"", "them", "other", "others", "sender", "contact", "they", "other person", "unknown"}


def _sender(value: Any) -> str:
    if not isinstance(value, str):
        value = "" if value is None else str(value)
    token = value.strip().casefold()
    if token in _ME:
        return "me"
    if token in _THEM:
        return "them"
    return value


def _category(value: Any) -> str:
    if isinstance(value, str) and value.strip().casefold() in _CATEGORIES:
        return value.strip().casefold()
    return "none"


def _severity(value: Any) -> int:
    if isinstance(value, bool) or value is None:
        return 1
    number: int | None = None
    if isinstance(value, int):
        number = value
    elif isinstance(value, float):
        number = int(value)
    elif isinstance(value, str):
        stripped = value.strip()
        try:
            number = int(stripped)
        except ValueError:
            try:
                number = int(float(stripped))
            except ValueError:
                return 1
    if number is None:
        return 1
    if number < 1:
        return 1
    if number > 5:
        return 5
    return number


def _timestamp(item: dict[str, Any]) -> str:
    if "timestamp" in item:
        raw = item.get("timestamp")
    else:
        raw = item.get("timestamp_raw")
    if not isinstance(raw, str):
        return ""
    return raw


def _valid_extract(data: Any) -> bool:
    return isinstance(data, dict) and isinstance(data.get("messages"), list)


def normalise_messages(data: Any) -> tuple[list[dict[str, Any]], str]:
    raw_messages = data.get("messages") if isinstance(data, dict) else None
    if not isinstance(raw_messages, list):
        raw_messages = []
    messages: list[dict[str, Any]] = []
    for item in raw_messages:
        if not isinstance(item, dict):
            continue
        text = item.get("text")
        if not isinstance(text, str) or not text.strip():
            continue
        messages.append(
            {
                "timestamp_raw": _timestamp(item),
                "sender": _sender(item.get("sender")),
                "text": text,
                "category": _category(item.get("category")),
                "severity": _severity(item.get("severity")),
            }
        )
    summary = data.get("summary") if isinstance(data, dict) else ""
    if not isinstance(summary, str):
        summary = ""
    return messages, summary


def vision_messages(data: bytes, mime: str) -> list[dict[str, Any]]:
    return [
        system_message(EXTRACT_SYSTEM),
        user_message(text_part(EXTRACT_TASK), image_part(data, mime)),
    ]


def extract_image(data: bytes, mime: str) -> dict[str, Any]:
    image_id = hashlib.sha256(data).hexdigest()
    parsed, info = run_chain(vision_messages(data, mime), "extract", EXTRACT_PROMPT_VERSION, _valid_extract)
    if parsed is None:
        return {
            "image_id": image_id,
            "status": "failed",
            "model": None,
            "messages": [],
            "summary": "",
            "error": info,
        }
    messages, summary = normalise_messages(parsed)
    return {
        "image_id": image_id,
        "status": "ok",
        "model": info,
        "messages": messages,
        "summary": summary,
        "error": None,
    }
