"""Did the draft name the failure that the maker recalled later? Another language model compares."""

import asyncio

import pandas as pd
from pydantic import BaseModel, Field

QUESTION = """An early report describes a problem of a vehicle, based on complaints of drivers. \
Later the maker recalled the same part of this vehicle.

Early report:
{failure}

Recall notices, one per line:
{answer}

Did the early report already point to the problem of at least one of these notices? Say yes if the \
same thing goes wrong: the same component fails in the same way, or drivers see the same effect. \
The report may miss the cause, and it may list more effects than the notice. Say no if they only \
share the part, the danger, or a general word such as "malfunction"."""


class Verdict(BaseModel):
    why: str = Field(description="One short sentence that compares the two problems")
    same: bool


async def judge(model, failures, answers) -> list[Verdict]:
    ask = model.with_structured_output(Verdict)
    questions = [
        QUESTION.format(answer=answer, failure=failure)
        for failure, answer in zip(failures, answers, strict=True)
    ]
    return await asyncio.gather(*map(ask.ainvoke, questions))


def other_recall(row, results: pd.DataFrame) -> str:
    """A recall of another maker, for the same part where possible. Vehicles of one maker often
    share a recall, so they would not be a fair comparison."""
    others = results[results.make != row.make]
    same_part = others[others.part == row.part]
    return (same_part if len(same_part) else others).answer.iloc[0]


async def compare_with_recalls(model, results: pd.DataFrame) -> pd.DataFrame:
    """`same` is the verdict. `luck` is the verdict for the recall of another maker. It shows how
    often the judge says yes without a reason."""
    results = results.sample(frac=1, random_state=0)
    verdicts = await judge(model, results.failure, results.answer)
    others = [other_recall(row, results) for row in results.itertuples()]
    others = await judge(model, results.failure, others)
    return results.assign(
        same=[verdict.same for verdict in verdicts],
        why=[verdict.why for verdict in verdicts],
        luck=[verdict.same for verdict in others],
    )
