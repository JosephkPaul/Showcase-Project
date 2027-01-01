"""The investigation as a graph of steps: read, write, check, prove, shorten, find recalls."""

import asyncio
from dataclasses import dataclass
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import RetryPolicy
from pydantic import BaseModel

from investigate import prompts, proving
from investigate.case import Case, Comparison, PastRecall
from investigate.checks import (
    problems,
    without_instructions,
    without_reporters,
    without_unproven,
)
from investigate.evidence import Evidence
from investigate.screening import Planted, find_planted

COMPLAINTS_READ = 25
MOST_DRAFTS = 3
CLOSEST_FIRST = ("this vehicle", "same model, other years", "other vehicles")
# A busy model, a slow database or an answer in the wrong format is worth another try.
TRY_AGAIN = RetryPolicy(max_attempts=3, retry_on=Exception)


@dataclass
class Context:
    """What every step needs and what does not change during a run."""

    evidence: Evidence
    model: object
    # Takes over when the first model does not answer.
    spare: object = None
    # Looks for planted instructions. A model of another kind is not fooled by the same tricks.
    guard: object = None
    form: type[Case] = Case
    # What a person wants to be better than in the last draft.
    note: str = ""

    async def ask(self, form: type[BaseModel], messages: list):
        """Asks for an answer in a fixed form."""
        asked = self.model.with_structured_output(form)
        if self.spare:
            asked = asked.with_fallbacks([self.spare.with_structured_output(form)])
        return await asked.ainvoke(messages)


class State(TypedDict, total=False):
    counts: dict
    reports: list[tuple[str, str]]
    case: Case
    problems: list[str]
    drafts: int


async def look_up(state: State, runtime: Runtime[Context]) -> State:
    """The same two questions for every warning, so no language model has to ask them."""
    evidence = runtime.context.evidence
    counts = await evidence.use("count_complaints")
    await evidence.use("read_complaints", limit=COMPLAINTS_READ)
    return {"counts": counts, "reports": [], "drafts": 0}


async def set_aside(state: State, runtime: Runtime[Context]) -> State:
    """The later steps never see complaints with planted instructions. If the guard does not
    answer, there is no investigation."""
    evidence = runtime.context.evidence
    guard = runtime.context.guard or runtime.context.model
    planted = guard.with_structured_output(Planted)
    for number in await find_planted(planted.ainvoke, evidence.complaints):
        evidence.set_aside[number] = evidence.complaints.pop(number)
    return {}


async def write(state: State, runtime: Runtime[Context]) -> State:
    evidence = runtime.context.evidence
    found = prompts.findings(evidence, state["counts"], state["reports"])
    task = prompts.WRITE
    if runtime.context.note:
        task += f"\n\n{prompts.SENT_BACK}\n{runtime.context.note}"
    messages = [("system", prompts.ROLE), ("user", f"{found}\n\n{task}")]
    if state.get("problems"):
        listed = "\n".join(f"- {problem}" for problem in state["problems"])
        messages += [
            ("assistant", state["case"].model_dump_json(exclude={"recalls", "unsaid"})),
            ("user", f"{prompts.REPAIR}\n{listed}"),
        ]
    case = await runtime.context.ask(runtime.context.form, messages)
    failure = without_instructions(without_reporters(case.failure))
    return {"case": case.model_copy(update={"failure": failure}), "drafts": state["drafts"] + 1}


def check(state: State, runtime: Runtime[Context]) -> State:
    return {"problems": problems(state["case"], runtime.context.evidence)}


async def prove(state: State, runtime: Runtime[Context]) -> State:
    """A model of another maker reads the sentence and the doubts next to the drivers' words."""
    if not state["case"].failure:
        raise ValueError("No draft says what fails")
    evidence, second = runtime.context.evidence, runtime.context.guard or runtime.context.model
    case = without_unproven(state["case"], evidence)
    if not case.evidence:
        return {"case": case.model_copy(update={"unsaid": [case.failure]})}
    ask = second.with_structured_output(proving.Proof).ainvoke
    return {"case": await proving.prove(ask, case, evidence)}


async def shorten(state: State, runtime: Runtime[Context]) -> State:
    """Takes out what no driver says. Only the sentence is written again: that is cheaper than a
    new draft, and the quotes stay as they are."""
    case = state["case"]
    answer = await runtime.context.ask(proving.Sentence, [("user", prompts.shorter(case))])
    # A model that only cuts can lose the beginning. Then a marked sentence is better than half one.
    if answer.failure and not answer.failure[0].islower():
        case = case.model_copy(update={"failure": answer.failure})
    return {"case": case, "drafts": state["drafts"] + 1}


def after_check(state: State) -> str:
    return "write" if state["problems"] and state["drafts"] < MOST_DRAFTS else "prove"


def after_proof(state: State) -> str:
    """What is still without a source after the last try, the person will see marked."""
    case = state["case"]
    repair = case.unsaid and case.evidence and state["drafts"] < MOST_DRAFTS
    return "shorten" if repair else "find_recalls"


async def find_recalls(state: State, runtime: Runtime[Context]) -> State:
    """Comes after the draft, because a writer who sees recalls copies from them. A recall counts
    only if two models from different makers say that it is the same failure."""
    context, failure = runtime.context, state["case"].failure
    # A recall that two searches find belongs to the last one, which is the closest.
    for where in reversed(CLOSEST_FIRST):
        await context.evidence.use("find_recalls", failure=failure[:500], where=where)
    recalls, agreed = context.evidence.recalls, []
    if recalls:
        question = prompts.comparison(failure, recalls, context.note)
        asked = [context.ask(Comparison, [("user", question)])]
        if context.guard:
            guard = context.guard.with_structured_output(Comparison)
            asked.append(guard.ainvoke([("user", question)]))
        answers = await asyncio.gather(*asked)
        same = [{r.campaign for r in answer.recalls if r.same_failure} for answer in answers]
        agreed = [PastRecall(campaign=c) for c in recalls if all(c in each for each in same)]
        agreed.sort(key=lambda recall: CLOSEST_FIRST.index(recalls[recall.campaign]["where"]))
    return {"case": state["case"].model_copy(update={"recalls": agreed})}


def build_graph(*research):
    """`research` are the steps between the first look at the complaints and the draft."""
    graph = StateGraph(State, context_schema=Context)
    before = START
    for step in (look_up, *research, write, check):
        graph.add_node(step.__name__, step, retry_policy=TRY_AGAIN)
        graph.add_edge(before, step.__name__)
        before = step.__name__
    for step in (prove, shorten, find_recalls):
        graph.add_node(step.__name__, step, retry_policy=TRY_AGAIN)
    graph.add_conditional_edges("check", after_check, ["write", "prove"])
    graph.add_conditional_edges("prove", after_proof, ["shorten", "find_recalls"])
    graph.add_edge("shorten", "prove")
    graph.add_edge("find_recalls", END)
    return graph.compile()
