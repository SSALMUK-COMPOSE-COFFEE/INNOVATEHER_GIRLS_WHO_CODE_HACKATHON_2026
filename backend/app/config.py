from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
_DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
_DEFAULT_MODELS = "google/gemma-4-26b-a4b-it,nvidia/nemotron-3.5-super-vl,meta/muse-ember-1.1:free"
_DEFAULT_CORS = "http://localhost:5173,http://localhost:18762,http://127.0.0.1:18762"
MAX_IMAGE_BYTES = 10 * 1024 * 1024


def _load_env_file(path: Path) -> None:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError:
        return
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        name, value = line.split("=", 1)
        name = name.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if name and name not in os.environ:
            os.environ[name] = value


_load_env_file(_ENV_PATH)


def _csv(name: str, default: str) -> tuple[str, ...]:
    raw = os.environ.get(name, "").strip() or default
    return tuple(part.strip() for part in raw.split(",") if part.strip())


def _count(name: str) -> int:
    try:
        return max(0, int(os.environ.get(name, "").strip() or 0))
    except ValueError:
        raise RuntimeError(f"{name} must be a whole number") from None


@dataclass(frozen=True)
class Settings:
    api_key: str
    base_url: str
    models: tuple[str, ...]
    cors_origins: tuple[str, ...]
    trust_proxy: bool = False
    extract_per_client: int = 0
    extract_total: int = 0
    report_per_client: int = 0
    report_total: int = 0

    def __repr__(self) -> str:
        return f"Settings(llm_configured={bool(self.api_key)}, models={len(self.models)})"


def get_settings() -> Settings:
    return Settings(
        api_key=os.environ.get("OPENROUTER_API_KEY", "").strip(),
        base_url=os.environ.get("LLM_BASE_URL", "").strip() or _DEFAULT_BASE_URL,
        models=_csv("LLM_MODELS", _DEFAULT_MODELS),
        cors_origins=_csv("CORS_ORIGINS", _DEFAULT_CORS),
        trust_proxy=os.environ.get("TRUST_PROXY", "").strip() == "1",
        extract_per_client=_count("EXTRACT_PER_CLIENT_DAY"),
        extract_total=_count("EXTRACT_TOTAL_DAY"),
        report_per_client=_count("REPORT_PER_CLIENT_DAY"),
        report_total=_count("REPORT_TOTAL_DAY"),
    )
