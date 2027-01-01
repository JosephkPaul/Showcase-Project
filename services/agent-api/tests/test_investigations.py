import json

import pytest
from fakes import WARNING, ScriptedModel, a_case, a_proof, fake_server
from fastapi.testclient import TestClient
from langchain_core.language_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from app import investigations
from app.main import app
from investigate.evidence import FACTS, Evidence
from investigate.proving import Sentence

ASKED = WARNING.model_dump(mode="json")


@pytest.fixture
def ask(monkeypatch):
    def send(*answers, spare=(), planted=(), same=(), proofs=(), body=ASKED):
        models = {
            "model": ScriptedModel(*answers, same=same),
            "guard": ScriptedModel(planted=planted, same=same, proofs=proofs),
        }
        if spare:
            models["spare"] = ScriptedModel(*spare)
        monkeypatch.setattr(investigations, "evidence_server", lambda: fake_server([]))
        monkeypatch.setattr(investigations, "models_for_the_service", lambda: models)
        return TestClient(app).post("/investigations", json=body)

    return send


def events(response) -> list[tuple[str, dict]]:
    blocks = [block.splitlines() for block in response.text.strip().split("\n\n")]
    lines = [dict(line.split(": ", 1) for line in block) for block in blocks]
    return [(line["event"], json.loads(line["data"])) for line in lines]


def test_every_step_is_reported_and_the_case_comes_with_its_sources(ask):
    wrong = a_case(evidence=[{"complaint_id": "1", "words": "it burned down completely"}])
    *steps, (kind, result) = events(ask(wrong, a_case(), same=["21V002000"]))
    assert [step["found"] for _, step in steps] == [
        "Read 3 complaints",
        "Set aside because of planted instructions: 0",
        "Wrote draft 1",
        "Problems with the quotes: 2",
        "Wrote draft 2",
        "Every quote is real",
        "Every claim has a source",
        "Found 3 past recalls, 1 of them for this failure",
    ]
    assert kind == "case" and result["case"]["failure"] == "The engine may stall."
    assert result["complaints"]["2"] == "The engine died while turning left."
    assert result["facts"]["2"]["miles"] == 9_000
    assert result["read"] == {
        "complaints": 3,
        "crashes": 1,
        "fires": 1,
        "with_miles": 2,
        "median_miles": 9_000,
    }
    assert result["years"] == [{"model_year": 2013, "complaints": 2}]
    assert result["recalls"]["21V002000"]["text"] == "The engine may stall."


def test_the_person_sees_how_a_claim_without_a_source_goes_away(ask):
    guess = a_case(failure="The engine may stall because of a bad sensor.")
    shorter = Sentence(failure="The engine may stall.")
    steps = events(ask(guess, shorter, proofs=[a_proof(["because of a bad sensor"])]))
    assert [step["found"] for _, step in steps[4:7]] == [
        "Claims that no driver makes: 1",
        "Took the claims without a source out of the sentence",
        "Every claim has a source",
    ]


def test_without_any_known_miles_there_is_no_median():
    evidence = Evidence([], WARNING)
    evidence.complaints, evidence.facts = {"1": "It died."}, {"1": dict.fromkeys(FACTS)}
    counted = investigations.in_numbers(evidence)
    assert (counted["with_miles"], counted["median_miles"]) == (0, None)


def test_every_question_to_a_model_is_counted_and_has_a_price(monkeypatch):
    used = {"input_tokens": 1_000_000, "output_tokens": 0, "total_tokens": 1_000_000}
    answer = AIMessage("", usage_metadata=used, response_metadata={"model_name": "gpt-oss-20b"})

    class PaidModel(ScriptedModel):
        def with_structured_output(self, schema):
            scripted = super().with_structured_output(schema)
            return GenericFakeChatModel(messages=iter([answer])) | scripted

    models = {"model": PaidModel(a_case()), "guard": PaidModel()}
    monkeypatch.setattr(investigations, "evidence_server", lambda: fake_server([]))
    monkeypatch.setattr(investigations, "models_for_the_service", lambda: models)
    run = events(TestClient(app).post("/investigations", json=ASKED))[-1][1]["run"]
    # The guard reads the complaints and proves the draft, and both compare the recalls.
    assert (run["calls"], run["dollars"]) == (5, pytest.approx(5 * 0.07))


def test_a_second_model_takes_over_when_the_first_does_not_answer(ask):
    kind, result = events(ask(TimeoutError(), spare=[a_case(failure="It may stall.")]))[-1]
    assert kind == "case" and result["case"]["failure"] == "It may stall."


def test_the_person_sees_the_complaints_that_were_set_aside(ask):
    others = [a_case().evidence[0], {"complaint_id": "3", "words": "It is annoying"}]
    steps = events(ask(a_case(evidence=others), planted=["2"]))
    assert steps[1][1]["found"] == "Set aside because of planted instructions: 1"
    assert steps[-1][1]["set_aside"] == {"2": "The engine died while turning left."}


def test_a_failure_is_reported_without_details(ask):
    response = ask(*[RuntimeError("secret address")] * 3)
    kind, result = events(response)[-1]
    assert kind == "failed" and "secret" not in response.text


def test_a_wrong_question_is_refused(ask):
    assert ask(body=ASKED | {"model_year": 12}).status_code == 422
