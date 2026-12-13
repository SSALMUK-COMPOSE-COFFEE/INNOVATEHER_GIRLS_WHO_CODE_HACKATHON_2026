from __future__ import annotations

from collections.abc import Callable

from llmclient.pricing import Usage


class BudgetExceeded(Exception):
    pass


class BudgetGuard:
    def __init__(
        self,
        max_calls: int | None = None,
        max_tokens: int | None = None,
        allow: Callable[[], bool] | None = None,
    ) -> None:
        if max_calls is not None and max_calls < 0:
            raise ValueError("max_calls must be >= 0")
        if max_tokens is not None and max_tokens < 0:
            raise ValueError("max_tokens must be >= 0")
        self.max_calls = max_calls
        self.max_tokens = max_tokens
        self.allow = allow
        self.calls = 0
        self.tokens = 0

    def check(self, reserve_tokens: int = 0) -> None:
        if self.max_calls is not None and self.calls >= self.max_calls:
            raise BudgetExceeded(f"call limit reached ({self.calls}/{self.max_calls})")
        if self.max_tokens is not None and self.tokens + max(reserve_tokens, 0) > self.max_tokens:
            raise BudgetExceeded(f"token limit reached ({self.tokens}+{reserve_tokens}>{self.max_tokens})")
        if self.allow is not None and not self.allow():
            raise BudgetExceeded("budget callback refused")

    def consume(self, usage: Usage) -> None:
        self.calls += 1
        self.tokens += usage.input_tokens + usage.output_tokens
