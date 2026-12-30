"""The language model. Any service with the same interface as OpenAI works: Databricks, Groq,
Ollama on a laptop, or Gemini."""

import os

from langchain_core.rate_limiters import InMemoryRateLimiter
from langchain_openai import ChatOpenAI

# In our comparison, it named the failures as well as its big sister, and quoted more carefully.
# Its training data ends in June 2024. That is documented, so later recalls are a fair test.
DEFAULT = "databricks-gpt-oss-20b"
# The big sister. It is rarely busy at the same time.
SPARE = "databricks-gpt-oss-120b"
# Finds planted instructions far better than the other models, and rejects hardly any honest text.
GUARD = "databricks-llama-4-maverick"
# An answer takes 2 to 10 seconds. Now and then a call hangs, and then it is faster to ask again.
TIMEOUT = 25
# The free workspace allows about one call per second for each model.
CALLS_PER_SECOND = 0.8
_limits: dict[str, InMemoryRateLimiter] = {}


def chat_model(name: str | None = None, **settings) -> ChatOpenAI:
    name = name or os.environ.get("MODEL_NAME") or DEFAULT
    limit = _limits.setdefault(name, InMemoryRateLimiter(requests_per_second=CALLS_PER_SECOND))
    url, key = os.environ.get("MODEL_URL"), os.environ.get("MODEL_KEY", "not-needed")
    if not url:
        url, key = databricks()
    defaults = {"temperature": 0, "timeout": TIMEOUT, "max_retries": 6, "rate_limiter": limit}
    if "gpt-oss" in name:
        defaults["reasoning_effort"] = "low"  # As in all our tests. More costs time and money.
    return ChatOpenAI(model=name, base_url=url, api_key=key, **(defaults | settings))


def models_for_the_service() -> dict[str, ChatOpenAI]:
    """A person is waiting, so after two tries the second model takes over. A service of your own,
    set with MODEL_URL, has only one model."""
    first = chat_model(max_retries=1)
    if os.environ.get("MODEL_URL"):
        return {"model": first}
    return {"model": first, "spare": chat_model(SPARE, max_retries=1), "guard": chat_model(GUARD)}


def databricks():
    """Signs in as the current user, job or app. The key is short-lived and renewed by itself."""
    from databricks.sdk import WorkspaceClient

    config = WorkspaceClient().config
    return (
        f"{config.host}/serving-endpoints",
        lambda: config.authenticate()["Authorization"].removeprefix("Bearer "),
    )
