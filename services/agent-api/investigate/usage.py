"""What one investigation costs."""

import time

from langchain_core.callbacks import UsageMetadataCallbackHandler

# Dollars for a million tokens read and written, from the price list of Databricks in December 2026.
# The free workspace charges nothing: this is what the same work would cost a company.
PRICES = {
    "gpt-oss-20b": (0.07, 0.30),
    "gpt-oss-120b": (0.15, 0.60),
    "llama-4-maverick": (0.50, 1.50),
}


def price(model: str) -> tuple[float, float]:
    """A model on your own computer has no price."""
    return next((price for name, price in PRICES.items() if name in model), (0, 0))


class Usage(UsageMetadataCallbackHandler):
    """Counts the calls, tokens, seconds and dollars of one investigation."""

    def __init__(self):
        super().__init__()
        self.calls = 0
        self.begin = time.monotonic()

    def on_llm_end(self, response, **kwargs):
        self.calls += 1
        super().on_llm_end(response, **kwargs)

    @property
    def tokens(self) -> int:
        return sum(used["total_tokens"] for used in self.usage_metadata.values())

    @property
    def dollars(self) -> float:
        total = 0
        for model, used in self.usage_metadata.items():
            read, written = price(model)
            total += read * used["input_tokens"] + written * used["output_tokens"]
        return total / 1_000_000

    @property
    def seconds(self) -> float:
        return time.monotonic() - self.begin

    def summary(self) -> dict:
        return {
            "models": sorted(self.usage_metadata),
            "calls": self.calls,
            "tokens": self.tokens,
            "seconds": round(self.seconds, 1),
            "dollars": round(self.dollars, 6),
        }
