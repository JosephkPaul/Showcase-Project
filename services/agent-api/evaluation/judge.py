"""Did the draft name the failure that the maker recalled later? Another language model compares."""

import asyncio

import pandas as pd
from pydantic import BaseModel, Field

QUESTION = """A recall notice and an early report describe a problem of the same vehicle part.

Recall notice, written later by the maker:
{answer}

Early report:
{failure}

Do they describe the same failure? The same thing must go wrong. It is fine if only one of them \
knows the cause. It is not the same if only the part or the danger is the same."""


class Verdict(BaseModel):
    why: str = Field(description="One short sentence")
    same: bool


async def judge(model, failures, answers) -> list[bool]:
    ask = model.with_structured_output(Verdict)
    questions = [
        QUESTION.format(answer=answer, failure=failure)
        for failure, answer in zip(failures, answers, strict=True)
    ]
    return [verdict.same for verdict in await asyncio.gather(*map(ask.ainvoke, questions))]


async def named_the_failure(model, results: pd.DataFrame) -> tuple[pd.Series, float]:
    """The verdict for each warning with a recall, and how often the judge says yes by luck: for
    the recall of another vehicle, with the same part where possible."""
    done = results[results.error.isna() & results.answer.notna()].sort_values("part")
    same = await judge(model, done.failure, done.answer)
    luck = await judge(model, done.failure, [*done.answer[1:], *done.answer[:1]])
    return pd.Series(same, index=done.index, dtype=object), sum(luck) / max(len(luck), 1)
