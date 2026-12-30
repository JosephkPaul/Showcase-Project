"""Three ways to do the research. The look at the data, the writing and the check are the same."""

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware
from langgraph.runtime import Runtime

from investigate import INVESTIGATION, prompts
from investigate.graph import Context, State, build_graph, find_recalls

# An agent that goes round in circles must stop at some point.
MOST_CALLS = 8

ONE_AGENT = """Investigate the warning with your tools. Search the complaints for words that \
belong to the failure, to see how many drivers report it. Look for recalls of this vehicle and \
of other vehicles. Stop as soon as you know enough. Then report in at most 200 words what fails, \
how many drivers report it, which recalls matter, and what speaks against a safety defect."""

TEAM = {
    "complaint reader": (
        ["read_complaints", "count_complaints"],
        """Your job: find out what fails. Search the complaints for words that belong to the \
failure, to see how many drivers report it. Report in at most 120 words: each kind of failure \
with the complaint numbers.""",
    ),
    "recall specialist": (
        ["find_recalls"],
        """Your job: find out whether the failure was already recalled for this vehicle, and \
whether other vehicles had a recall for the same failure. Report in at most 120 words.""",
    ),
    "sceptic": (
        ["read_complaints", "count_complaints"],
        """Your job: look for reasons why this is not a safety defect: wear, different failures \
mixed together, a wave of complaints after news, or drivers repeating each other. Check your \
suspicion with the tools. Report in at most 120 words what holds and what does not.""",
    ),
}


async def ask(context: Context, state: State, job: str, tools: list[str]) -> str:
    agent = create_agent(
        context.model,
        context.evidence.tools(*tools),
        system_prompt=f"{prompts.ROLE}\n\n{job}",
        middleware=[ModelCallLimitMiddleware(run_limit=MOST_CALLS, exit_behavior="end")],
    )
    found = prompts.findings(context.evidence, state["counts"], state["reports"])
    result = await agent.ainvoke({"messages": [("user", found)]})
    return result["messages"][-1].text


async def one_agent(state: State, runtime: Runtime[Context]) -> State:
    report = await ask(runtime.context, state, ONE_AGENT, [])
    return {"reports": [("investigator", report)]}


async def team(state: State, runtime: Runtime[Context]) -> State:
    """Each specialist sees the reports of those before."""
    reports = []
    for name, (tools, job) in TEAM.items():
        reports.append(
            (name, await ask(runtime.context, {**state, "reports": reports}, job, tools))
        )
    return {"reports": reports}


WAYS = {
    "fixed steps": build_graph(find_recalls),
    "one agent": build_graph(one_agent),
    "team": build_graph(team),
    # What the service uses, with the step against planted instructions and without a guess.
    "chosen": INVESTIGATION,
}
