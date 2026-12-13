from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    image_count: int = 0

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


@dataclass(frozen=True)
class Pricing:
    input_per_mtok: float = 0
    output_per_mtok: float = 0
    per_image: float = 0

    def cost_micro(self, usage: Usage) -> int:
        value = (
            usage.input_tokens * self.input_per_mtok
            + usage.output_tokens * self.output_per_mtok
            + usage.image_count * self.per_image * 1_000_000
        )
        return int(round(value))
