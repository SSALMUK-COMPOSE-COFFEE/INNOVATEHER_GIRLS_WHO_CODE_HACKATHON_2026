from __future__ import annotations

import json
import re
from typing import Any

_FENCE = re.compile(r"```[ \t]*([A-Za-z0-9_-]*)[ \t]*\r?\n?(.*?)```", re.DOTALL)
_CLOSERS = {"{": "}", "[": "]"}


def _balanced_end(text: str, start: int) -> int | None:
    stack: list[str] = []
    in_string = False
    escaped = False
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char in _CLOSERS:
            stack.append(_CLOSERS[char])
        elif char in "}]":
            if not stack or stack.pop() != char:
                return None
            if not stack:
                return index + 1
    return None


def _blocks(text: str) -> list[str]:
    found: list[str] = []
    for index, char in enumerate(text):
        if char in _CLOSERS:
            end = _balanced_end(text, index)
            if end is not None:
                found.append(text[index:end])
    return found


def _loads(text: str) -> tuple[bool, Any]:
    try:
        return True, json.loads(text)
    except (ValueError, TypeError):
        return False, None


def unfence(text: str) -> str:
    stripped = (text or "").strip()
    fences = _FENCE.findall(stripped)
    candidates: list[str] = []
    for lang, body in fences:
        if lang.lower() in ("json", ""):
            candidates.append(body.strip())
    candidates.extend(body.strip() for _, body in fences)
    candidates.append(stripped)
    for candidate in candidates:
        if _loads(candidate)[0]:
            return candidate
    for candidate in candidates:
        blocks = _blocks(candidate)
        for block in blocks:
            if _loads(block)[0]:
                return block
        if blocks:
            return blocks[0]
    return stripped


def parse_json(text: str) -> Any:
    if not isinstance(text, str):
        raise ValueError("expected text")
    ok, value = _loads(text)
    if ok:
        return value
    ok, value = _loads(unfence(text))
    if ok:
        return value
    raise ValueError("no JSON object or array found")
