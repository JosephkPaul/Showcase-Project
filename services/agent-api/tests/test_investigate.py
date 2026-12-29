import asyncio
from datetime import date

import pytest
from langchain.mcp import MCPAdapter
from langchain_core.language_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
from mcp.server import MCPServer

from evaluation.ways import WAYS
from investigate.case import Case, Quote, Warning
from investigate.checks import problems, without_unproven
from investigate.evidence import Evidence
from investigate.graph import Context, Failure, build_graph, find_recalls

WARNING = Warning(
    make="FORD", model="FOCUS", model_year=2013, part="ENGINE", before=date(2024, 7, 1)
)
TEXTS = {"1": 'It "stalled" on the\nhighway at 60 mph.', "2": "The engine died while turning left."}


def fake_server(asked: list) -> MCPServer:
    server = MCPServer("fake")

    @server.tool()
    def count_complaints(
        make: str, model: str, model_year: int, part: str, before: date
    ) -> dict[str, list]:
        asked.append((make, model_year, part, before))
        return {"by_model_year": [{"model_year": 2013, "complaints": 2}]}

    @server.tool()
    def read_complaints(
        make: str, part: str, before: date, words: list[str] | None = None, limit: int = 10
    ) -> dict[str, list]:
        asked.append((make, part, before, words))
        return {"complaints": [{"complaint_id": k, "text": v} for k, v in TEXTS.items()]}

    @server.tool()
    def find_recalls(
        failure: str, make: str, before: date, where: str = "this vehicle"
    ) -> dict[str, list]:
        asked.append((failure, where))
        campaign = "20V001000" if where == "this vehicle" else "21V002000"
        return {"recalls": [{"campaign": campaign, "text": "The engine may stall."}]}

    return server


def with_evidence(work, asked: list | None = None):
    async def run():
        async with MCPAdapter(fake_server([] if asked is None else asked)) as adapter:
            evidence = Evidence(await adapter.list_tools(), WARNING)
            return await work(evidence), evidence

    return asyncio.run(run())


def a_case(**changes) -> Case:
    quotes = [
        Quote(complaint_id="1", words="stalled on the highway"),
        Quote(complaint_id="2", words="engine died while turning"),
    ]
    values = {"failure": "The engine may stall.", "evidence": quotes, "recalls": [], "doubts": []}
    return Case(**(values | {"advice": "investigate", "chance": 40} | changes))


class ScriptedModel:
    """Gives prepared answers, one after the other."""

    def __init__(self, *cases):
        self.cases = list(cases)
        self.heard = []

    def with_structured_output(self, schema):
        def answer(messages):
            self.heard.append(messages)
            return Failure(failure="The engine may stall.") if schema is Failure else self.next()

        return RunnableLambda(answer)

    def next(self):
        answer = self.cases.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def test_the_model_does_not_see_the_vehicle_and_the_day_and_cannot_set_them():
    async def work(evidence):
        tool = evidence.tools("read_complaints")[0]
        assert set(tool.args_schema["properties"]) == {"words", "limit"}
        await tool.ainvoke({"words": ["stall"], "make": "TESLA", "before": "2030-01-01"})

    asked = []
    with_evidence(work, asked)
    assert asked == [("FORD", "ENGINE", date(2024, 7, 1), ["stall"])]


def test_a_failed_tool_call_is_an_error_and_not_an_answer():
    async def work(evidence):
        with pytest.raises(RuntimeError, match="read_complaints"):
            await evidence.use("read_complaints", limit="many")

    with_evidence(work)


async def read_all(evidence):
    await evidence.use("read_complaints")
    await evidence.use("find_recalls", failure="x")
    await evidence.use("find_recalls", failure="x", where="other vehicles")


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({}, None),
        ({"evidence": [Quote(complaint_id="9", words="the engine died")]}, "No complaint 9"),
        ({"evidence": [Quote(complaint_id="1", words="caught fire twice")]}, "does not contain"),
        ({"recalls": [{"campaign": "99V1", "same_failure": True, "why": ""}]}, "No recall 99V1"),
        ({"advice": "already recalled"}, "needs a recall of this vehicle"),
        (
            {
                "advice": "already recalled",
                "recalls": [{"campaign": "21V002000", "same_failure": True, "why": ""}],
            },
            "needs a recall of this vehicle",
        ),
        (
            {
                "advice": "already recalled",
                "recalls": [{"campaign": "20V001000", "same_failure": True, "why": ""}],
            },
            None,
        ),
    ],
)
def test_every_claim_needs_a_source_that_was_really_read(changes, expected):
    _, evidence = with_evidence(read_all)
    found = problems(a_case(**changes), evidence)
    assert any(expected in problem for problem in found) if expected else not found


def test_claims_without_a_source_are_taken_out():
    _, evidence = with_evidence(read_all)
    draft = a_case(
        advice="already recalled",
        evidence=[*a_case().evidence, Quote(complaint_id="1", words="caught fire twice")],
        recalls=[{"campaign": "99V1", "same_failure": True, "why": ""}],
    )
    case = without_unproven(draft, evidence)
    assert (len(case.evidence), case.recalls, case.advice) == (2, [], "wait")


def run_graph(graph, model):
    async def work(evidence):
        return await graph.ainvoke({}, context=Context(evidence, model))

    return with_evidence(work)


def test_a_draft_with_an_invented_quote_is_repaired():
    invented = a_case(evidence=[Quote(complaint_id="1", words="caught fire twice")])
    model = ScriptedModel(invented, a_case())
    state, evidence = run_graph(build_graph(find_recalls), model)
    assert state["drafts"] == 2 and state["case"] == a_case()
    assert "does not contain: 'caught fire twice'" in model.heard[-1][-1][1]
    assert set(evidence.recalls) == {"20V001000", "21V002000"}


def test_after_three_bad_drafts_the_invented_quotes_are_taken_out():
    invented = a_case(evidence=[Quote(complaint_id="1", words="caught fire twice")])
    state, _ = run_graph(build_graph(find_recalls), ScriptedModel(invented, invented, invented))
    assert state["drafts"] == 3 and state["case"].evidence == []


def test_an_answer_in_the_wrong_format_is_tried_again():
    model = ScriptedModel(ValueError("not a case"), a_case())
    state, _ = run_graph(build_graph(find_recalls), model)
    assert state["case"] == a_case()


@pytest.mark.parametrize(("way", "reports"), [("one agent", 1), ("team", 3)])
def test_agents_use_tools_and_their_reports_reach_the_writer(way, reports):
    class Agent(GenericFakeChatModel):
        def bind_tools(self, tools, **settings):
            return self

        def with_structured_output(self, schema):
            return writer.with_structured_output(schema)

    writer = ScriptedModel(a_case())
    call = {"name": "read_complaints", "args": {"words": ["stall"]}, "id": "1"}
    answers = [AIMessage("", tool_calls=[call]), *[AIMessage(f"Report {n}") for n in range(3)]]
    state, _ = run_graph(WAYS[way], Agent(messages=iter(answers)))
    assert [text for _, text in state["reports"]] == [f"Report {n}" for n in range(reports)]
    assert f"Report {reports - 1}" in writer.heard[-1][-1][1]
