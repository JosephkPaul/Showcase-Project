import pytest
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, LLMResult

from investigate.usage import Usage


def answer_of(model: str, read: int, written: int) -> LLMResult:
    used = {"input_tokens": read, "output_tokens": written, "total_tokens": read + written}
    message = AIMessage("", usage_metadata=used, response_metadata={"model_name": model})
    return LLMResult(generations=[[ChatGeneration(message=message)]])


def test_every_call_costs_what_its_model_costs():
    usage = Usage()
    usage.on_llm_end(answer_of("databricks-gpt-oss-20b", 1_000_000, 0))
    usage.on_llm_end(answer_of("databricks-gpt-oss-120b", 0, 1_000_000))
    usage.on_llm_end(answer_of("a-model-on-my-computer", 1_000_000, 1_000_000))
    summary = usage.summary()
    assert (summary["calls"], summary["tokens"]) == (3, 4_000_000)
    assert summary["dollars"] == pytest.approx(0.07 + 0.60)
    assert summary["models"][0] == "a-model-on-my-computer"
