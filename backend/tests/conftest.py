import pytest

from app.limits import limiter
from app.llm import set_client_factory


@pytest.fixture(autouse=True)
def _isolate_llm_env(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-test-not-real")
    monkeypatch.setenv("LLM_BASE_URL", "http://llm.test/v1")
    monkeypatch.setenv(
        "LLM_MODELS",
        "google/gemma-4-26b-a4b-it,nvidia/nemotron-3.5-super-vl,meta/muse-ember-1.1:free",
    )
    for name in (
        "TRUST_PROXY",
        "EXTRACT_PER_CLIENT_DAY",
        "EXTRACT_TOTAL_DAY",
        "REPORT_PER_CLIENT_DAY",
        "REPORT_TOTAL_DAY",
    ):
        monkeypatch.delenv(name, raising=False)
    limiter.reset()
    set_client_factory(None)
    yield
    set_client_factory(None)
