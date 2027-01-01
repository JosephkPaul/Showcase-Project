"""The investigation as a graph of steps: research, write, check, repair if needed, compare."""

import asyncio
from dataclasses import dataclass
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import RetryPolicy
from pydantic import BaseModel, Field

from investigate import prompts
from investigate.case import Case, Comparison, PastRecall
from investigate.checks import problems, without_unproven
from investigate.evidence import Evidence
from investigate.screening import Planted, find_planted

COMPLAINTS_READ = 25
MOST_DRAFTS = 3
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


class Failure(BaseModel):
    failure: str = Field(description="One sentence")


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


async def find_recalls(state: State, runtime: Runtime[Context]) -> State:
    """The language model only names the failure. Code decides what happens with it."""
    evidence = runtime.context.evidence
    question = f"{prompts.shown(evidence.complaints)}\n\n{prompts.NAME_FAILURE}"
    named = await runtime.context.ask(Failure, [("system", prompts.ROLE), ("user", question)])
    for where in ("other vehicles", "this vehicle"):
        await evidence.use("find_recalls", failure=named.failure[:500], where=where)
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
            ("assistant", state["case"].model_dump_json()),
            ("user", f"{prompts.REPAIR}\n{listed}"),
        ]
    case = await runtime.context.ask(runtime.context.form, messages)
    return {"case": case, "drafts": state["drafts"] + 1}


def check(state: State, runtime: Runtime[Context]) -> State:
    return {"problems": problems(state["case"], runtime.context.evidence)}


def next_step(state: State) -> str:
    return "write" if state["problems"] and state["drafts"] < MOST_DRAFTS else "compare_recalls"


async def compare_recalls(state: State, runtime: Runtime[Context]) -> State:
    """A question of its own, because the writer got it wrong too often. A recall counts only if
    two models from different makers agree, and code makes the list."""
    context, recalls = runtime.context, runtime.context.evidence.recalls
    agreed = []
    if recalls:
        question = prompts.comparison(state["case"].failure, recalls, context.note)
        asked = [context.ask(Comparison, [("user", question)])]
        if context.guard:
            guard = context.guard.with_structured_output(Comparison)
            asked.append(guard.ainvoke([("user", question)]))
        answers = await asyncio.gather(*asked)
        same = [{r.campaign for r in answer.recalls if r.same_failure} for answer in answers]
        agreed = [PastRecall(campaign=c) for c in recalls if all(c in each for each in same)]
        agreed.sort(key=lambda recall: recalls[recall.campaign]["where"] != "this vehicle")
    return {"case": state["case"].model_copy(update={"recalls": agreed})}


def finish(state: State, runtime: Runtime[Context]) -> State:
    return {"case": without_unproven(state["case"], runtime.context.evidence)}


def build_graph(*research):
    """`research` are the steps between the first look at the data and the draft."""
    graph = StateGraph(State, context_schema=Context)
    before = START
    for step in (look_up, *research, write, check):
        graph.add_node(step.__name__, step, retry_policy=TRY_AGAIN)
        graph.add_edge(before, step.__name__)
        before = step.__name__
    graph.add_node(compare_recalls, retry_policy=TRY_AGAIN)
    graph.add_node(finish)
    graph.add_conditional_edges("check", next_step, ["write", "compare_recalls"])
    graph.add_edge("compare_recalls", "finish")
    graph.add_edge("finish", END)
    return graph.compile()
