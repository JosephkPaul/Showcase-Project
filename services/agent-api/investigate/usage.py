"""What one investigation costs."""

import time

from langchain_core.callbacks import UsageMetadataCallbackHandler


class Usage(UsageMetadataCallbackHandler):
    """Counts the calls, the tokens and the seconds of one investigation."""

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
    def seconds(self) -> float:
        return time.monotonic() - self.begin

    def summary(self) -> dict:
        return {
            "models": sorted(self.usage_metadata),
            "calls": self.calls,
            "tokens": self.tokens,
            "seconds": round(self.seconds, 1),
        }
