import llmclient


def test_exports() -> None:
    for name in [
        "Pricing",
        "Usage",
        "ChatResult",
        "CallRecord",
        "CacheStore",
        "CallRecorder",
        "MemoryCache",
        "BudgetExceeded",
        "BudgetGuard",
        "cache_key",
        "text_part",
        "image_part",
        "image_data_url",
        "system_message",
        "user_message",
        "unfence",
        "parse_json",
        "LLMClient",
        "make_client",
    ]:
        assert name in llmclient.__all__
        assert hasattr(llmclient, name)


def test_protocols() -> None:
    assert isinstance(llmclient.MemoryCache(), llmclient.CacheStore)
