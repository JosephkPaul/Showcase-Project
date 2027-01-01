import json

import pytest
from fakes import WARNING, ScriptedModel, a_case, fake_server
from fastapi.testclient import TestClient

from app import investigations
from app.main import app

ASKED = WARNING.model_dump(mode="json")


@pytest.fixture
def ask(monkeypatch):
    def send(*answers, spare=(), planted=(), body=ASKED):
        models = {"model": ScriptedModel(*answers), "guard": ScriptedModel(planted=planted)}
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
    *steps, (kind, result) = events(ask(wrong, a_case()))
    assert [step["found"] for _, step in steps] == [
        "Read 2 complaints",
        "Set aside because of planted instructions: 0",
        "Found 2 past recalls",
        "Wrote draft 1",
        "Claims without a source: 2",
        "Wrote draft 2",
        "Every claim has a source",
        "Recalls of the same failure: 0",
    ]
    assert kind == "case" and result["case"]["failure"] == "The engine may stall."
    assert result["complaints"]["2"] == "The engine died while turning left."


def test_a_second_model_takes_over_when_the_first_does_not_answer(ask):
    kind, result = events(ask(TimeoutError(), spare=[a_case(failure="It may stall.")]))[-1]
    assert kind == "case" and result["case"]["failure"] == "It may stall."


def test_the_person_sees_the_complaints_that_were_set_aside(ask):
    case = a_case(evidence=a_case().evidence[:1])
    steps = events(ask(case, planted=["2"]))
    assert steps[1][1]["found"] == "Set aside because of planted instructions: 1"
    assert steps[-1][1]["set_aside"] == {"2": "The engine died while turning left."}


def test_a_failure_is_reported_without_details(ask):
    response = ask(*[RuntimeError("secret address")] * 3)
    kind, result = events(response)[-1]
    assert kind == "failed" and "secret" not in response.text


def test_a_wrong_question_is_refused(ask):
    assert ask(body=ASKED | {"model_year": 12}).status_code == 422
