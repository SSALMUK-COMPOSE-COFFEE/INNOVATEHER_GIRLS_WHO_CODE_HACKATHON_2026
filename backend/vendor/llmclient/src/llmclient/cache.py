from __future__ import annotations

import hashlib
from collections.abc import Iterable
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class CacheStore(Protocol):
    def get(self, key: str) -> Any | None: ...

    def set(self, key: str, value: Any) -> None: ...


class MemoryCache:
    def __init__(self) -> None:
        self.data: dict[str, Any] = {}

    def get(self, key: str) -> Any | None:
        return self.data.get(key)

    def set(self, key: str, value: Any) -> None:
        self.data[key] = value

    def __len__(self) -> int:
        return len(self.data)

    def __contains__(self, key: object) -> bool:
        return key in self.data


def _feed(digest: Any, tag: bytes, value: bytes) -> None:
    digest.update(tag)
    digest.update(len(value).to_bytes(8, "big"))
    digest.update(value)


def cache_key(purpose: str, prompt_version: str, inputs: Iterable[bytes | str], model: str | None = None) -> str:
    if not isinstance(purpose, str) or not purpose:
        raise ValueError("purpose is required")
    if not isinstance(prompt_version, str):
        raise ValueError("prompt_version must be str")
    if isinstance(inputs, (str, bytes, bytearray, memoryview)):
        raise TypeError("inputs must be an iterable of bytes or str")
    digest = hashlib.sha256(b"llmclient-cache-v1")
    _feed(digest, b"p", purpose.encode())
    _feed(digest, b"v", prompt_version.encode())
    _feed(digest, b"m", (model or "").encode())
    for item in inputs:
        if isinstance(item, str):
            _feed(digest, b"s", item.encode())
        elif isinstance(item, (bytes, bytearray, memoryview)):
            _feed(digest, b"b", bytes(item))
        else:
            raise TypeError("cache inputs must be bytes or str")
    return digest.hexdigest()
