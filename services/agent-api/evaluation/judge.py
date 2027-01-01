"""Did the draft name the failure that the maker recalled later? Another language model compares."""

import asyncio
from types import SimpleNamespace

import pandas as pd
from pydantic import BaseModel, Field

from evaluation.cases import as_warning
from investigate import prompts
from investigate.case import Case, Comparison, Doubt
from investigate.proving import Proof, prove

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


async def confirmed(model, drafts: pd.DataFrame) -> float:
    """A third model compares the recalls that the first two agreed on. It overlooks the same traps
    as they do, so this finds a step that broke and not every wrong recall."""
    ask = model.with_structured_output(Comparison)
    some = drafts[drafts.listed.map(len) > 0]
    questions = map(prompts.comparison, some.failure, some.listed)
    answers = await asyncio.gather(*[ask.ainvoke([("user", question)]) for question in questions])
    yes = [
        recall.campaign in listed and recall.same_failure
        for answer, listed in zip(answers, some.listed, strict=True)
        for recall in answer.recalls
    ]
    return sum(yes) / some.listed.map(len).sum()


def as_case(row) -> Case:
    return Case(**{name: getattr(row, name) for name in Case.model_fields})


async def proven(model, drafts: pd.DataFrame) -> dict:
    """A third model looks again for the source of every claim and the meaning of every doubt.
    Claims that the person sees marked do not count, because nobody is misled by them."""
    ask = model.with_structured_output(Proof).ainvoke
    cases = [as_case(row) for row in drafts.itertuples()]
    # It also sees the doubts that did not reach the person. It does not know which ones those are.
    both = [
        case.model_copy(update={"doubts": [*case.doubts, *map(Doubt.model_validate, refused)]})
        for case, refused in zip(cases, drafts.refused, strict=True)
    ]
    evidence = [
        SimpleNamespace(complaints=row.texts, warning=as_warning(row))
        for row in drafts.itertuples()
    ]
    checked = [prove(ask, case, seen) for case, seen in zip(both, evidence, strict=True)]
    pairs = list(zip(cases, await asyncio.gather(*checked), strict=True))
    good = [set(again.unsaid) <= set(case.unsaid) for case, again in pairs]
    shown = sum(len(again.doubts) for _, again in pairs)
    kept = sum(doubt in again.doubts for case, again in pairs for doubt in case.doubts)
    doubts, refused = sum(len(case.doubts) for case in cases), drafts.refused.map(len).sum()
    return {
        "sentences_proven": sum(good) / len(good),
        "doubts_confirmed": kept / max(doubts, 1),
        "doubts_refused_rightly": 1 - (shown - kept) / max(refused, 1),
    }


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
