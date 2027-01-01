"""Stand-ins for the evidence server and the language model."""

from datetime import date

from langchain_core.runnables import RunnableLambda
from mcp.server import MCPServer

from investigate.case import Case, Compared, Comparison, Quote, Warning
from investigate.graph import Failure
from investigate.screening import Planted, PlantedText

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


def a_case(**changes) -> Case:
    quotes = [
        Quote(complaint_id="1", words="stalled on the highway"),
        Quote(complaint_id="2", words="engine died while turning"),
    ]
    values = {"failure": "The engine may stall.", "evidence": quotes, "recalls": [], "doubts": []}
    return Case(**(values | changes))


class ScriptedModel:
    """Gives prepared answers: the cases one after the other, all others always the same."""

    def __init__(self, *cases, planted=(), same=()):
        self.cases = list(cases)
        self.always = {
            Planted: Planted(texts=[PlantedText(complaint_id=n, words="") for n in planted]),
            Failure: Failure(failure="The engine may stall."),
            Comparison: Comparison(
                recalls=[Compared(campaign=c, what_fails="", same_failure=True) for c in same]
            ),
        }
        self.heard = []

    def with_structured_output(self, schema):
        def answer(messages):
            self.heard.append(messages)
            return self.always.get(schema) or self.next()

        return RunnableLambda(answer)

    def next(self):
        answer = self.cases.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer
