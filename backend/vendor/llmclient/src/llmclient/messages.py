from __future__ import annotations

import base64
from collections.abc import Iterable, Mapping
from typing import Any


def image_data_url(data: bytes, mime: str = "image/webp") -> str:
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise TypeError("data must be bytes")
    if not mime or "/" not in mime:
        raise ValueError("mime must look like type/subtype")
    encoded = base64.b64encode(bytes(data)).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def text_part(text: str) -> dict[str, Any]:
    if not isinstance(text, str):
        raise TypeError("text must be str")
    return {"type": "text", "text": text}


def image_part(data: bytes, mime: str = "image/webp", detail: str | None = None) -> dict[str, Any]:
    image_url: dict[str, Any] = {"url": image_data_url(data, mime)}
    if detail is not None:
        image_url["detail"] = detail
    return {"type": "image_url", "image_url": image_url}


def system_message(text: str) -> dict[str, Any]:
    if not isinstance(text, str):
        raise TypeError("text must be str")
    return {"role": "system", "content": text}


def user_message(*parts: dict[str, Any] | str) -> dict[str, Any]:
    if not parts:
        raise ValueError("user_message needs at least one part")
    content = [text_part(part) if isinstance(part, str) else dict(part) for part in parts]
    return {"role": "user", "content": content}


def count_images(messages: Iterable[Mapping[str, Any]]) -> int:
    total = 0
    for message in messages:
        content = message.get("content") if isinstance(message, Mapping) else None
        if isinstance(content, list):
            total += sum(1 for part in content if isinstance(part, Mapping) and part.get("type") == "image_url")
    return total
