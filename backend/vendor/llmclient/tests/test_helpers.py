import base64

import pytest

from llmclient import (
    BudgetExceeded,
    BudgetGuard,
    MemoryCache,
    Pricing,
    Usage,
    cache_key,
    count_images,
    image_data_url,
    image_part,
    system_message,
    text_part,
    user_message,
)


def test_message_builders() -> None:
    assert text_part("hi") == {"type": "text", "text": "hi"}
    url = image_data_url(b"\x00\x01", "image/webp")
    assert url == "data:image/webp;base64," + base64.b64encode(b"\x00\x01").decode()
    part = image_part(b"abc")
    assert part == {"type": "image_url", "image_url": {"url": "data:image/webp;base64,YWJj"}}
    assert image_part(b"abc", "image/png", detail="low")["image_url"] == {"url": "data:image/png;base64,YWJj", "detail": "low"}
    assert system_message("s") == {"role": "system", "content": "s"}
    message = user_message("look", image_part(b"a"), image_part(b"b"))
    assert message["role"] == "user"
    assert message["content"][0] == {"type": "text", "text": "look"}
    assert count_images([system_message("s"), message, {"role": "user", "content": "plain"}]) == 2
    with pytest.raises(ValueError):
        user_message()
    with pytest.raises(TypeError):
        image_data_url("str")


def test_pricing() -> None:
    pricing = Pricing(input_per_mtok=1400, output_per_mtok=7000, per_image=0.5)
    assert pricing.cost_micro(Usage(1000, 200, 2)) == 1000 * 1400 + 200 * 7000 + 1_000_000
    assert Pricing().cost_micro(Usage(5, 5, 5)) == 0
    assert Pricing(input_per_mtok=0.3).cost_micro(Usage(5)) == 2


def test_cache_key_stability() -> None:
    base = cache_key("match", "v1", [b"img", "text"], "m")
    assert base == cache_key("match", "v1", iter([b"img", "text"]), "m")
    assert len(base) == 64 and int(base, 16) >= 0
    assert base != cache_key("match", "v2", [b"img", "text"], "m")
    assert base != cache_key("locate", "v1", [b"img", "text"], "m")
    assert base != cache_key("match", "v1", [b"img", "text"], "other")
    assert base != cache_key("match", "v1", ["img", "text"], "m")
    assert base != cache_key("match", "v1", [b"imgtext"], "m")
    assert base != cache_key("match", "v1", [b"text", b"img"], "m")
    assert cache_key("match", "v1", []) == cache_key("match", "v1", [], None)
    with pytest.raises(TypeError):
        cache_key("match", "v1", "abc")
    with pytest.raises(TypeError):
        cache_key("match", "v1", [1])


def test_memory_cache() -> None:
    cache = MemoryCache()
    assert cache.get("k") is None
    cache.set("k", {"a": 1})
    assert cache.get("k") == {"a": 1}
    assert "k" in cache and len(cache) == 1


def test_budget_guard() -> None:
    guard = BudgetGuard(max_calls=2, max_tokens=100)
    guard.check(reserve_tokens=100)
    with pytest.raises(BudgetExceeded):
        guard.check(reserve_tokens=101)
    guard.consume(Usage(30, 10))
    assert guard.calls == 1 and guard.tokens == 40
    guard.consume(Usage(1, 1))
    with pytest.raises(BudgetExceeded):
        guard.check()
    with pytest.raises(BudgetExceeded):
        BudgetGuard(allow=lambda: False).check()
    BudgetGuard().check(reserve_tokens=10**9)
