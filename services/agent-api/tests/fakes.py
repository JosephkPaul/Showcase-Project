"""Stand-ins for the evidence server and the language model."""

from datetime import date

from langchain_core.runnables import RunnableLambda
from mcp.server import MCPServer

from investigate.case import Case, Compared, Comparison, Quote, Warning
from investigate.proving import Claim, Proof, Shown
from investigate.screening import Planted, PlantedText

WARNING = Warning(
    make="FORD", model="FOCUS", model_year=2013, part="ENGINE", before=date(2024, 7, 1)
)
COMPLAINTS = [
    {"text": 'It "stalled" on the\nhighway at 60 mph.', "miles": 120_000, "fire": True},
    {"text": "The engine died while turning left.", "miles": 9_000, "crash": True},
    {"text": "The belt squeaks. It is annoying.", "miles": None, "crash": False},
]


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
        return {"complaints": [{"complaint_id": str(n), **c} for n, c in enumerate(COMPLAINTS, 1)]}

    @server.tool()
    def find_recalls(
        failure: str, make: str, before: date, where: str = "this vehicle"
    ) -> dict[str, list]:
        asked.append((failure, where))
        campaigns = {"this vehicle": "20V001000", "other vehicles": "21V002000"}
        return {
            "recalls": [
                {"campaign": campaigns.get(where, "19V003000"), "text": "The engine may stall."}
            ]
        }

    return server


def a_case(**changes) -> Case:
    quotes = [
        Quote(complaint_id="1", words="stalled on the highway"),
        Quote(complaint_id="2", words="engine died while turning"),
    ]
    values = {"failure": "The engine may stall.", "evidence": quotes, "recalls": [], "doubts": []}
    return Case(**(values | changes))


def a_proof(unsaid=(), shown=(1, 2, 3)) -> Proof:
    """Finds a complaint for everything but these words, and agrees with these doubts."""
    return Proof(
        claims=[
            Claim(words="The engine may stall", complaint_id="1"),
            *[Claim(words=words, complaint_id="") for words in unsaid],
        ],
        reasons=[Shown(number=number, shown=True) for number in shown],
    )


class ScriptedModel:
    """Gives prepared answers: the cases one after the other, all others always the same."""

    def __init__(self, *cases, planted=(), same=(), proofs=()):
        self.cases, self.proofs = list(cases), list(proofs)
        self.always = {
            Planted: Planted(texts=[PlantedText(complaint_id=n, words="") for n in planted]),
            Comparison: Comparison(
                recalls=[Compared(campaign=c, what_fails="", same_failure=True) for c in same]
            ),
        }
        self.heard = []

    def with_structured_output(self, schema):
        def answer(messages):
            self.heard.append(messages)
            if schema is Proof:
                return self.next(self.proofs) if self.proofs else a_proof()
            return self.always.get(schema) or self.next(self.cases)

        return RunnableLambda(answer)

    def next(self, answers):
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer
