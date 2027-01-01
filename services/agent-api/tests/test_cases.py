import asyncio
import json
import re
from pathlib import Path
from types import SimpleNamespace

import httpx2
import pytest
from fakes import ScriptedModel, a_case, fake_server
from fastapi.testclient import TestClient
from test_investigations import events

from app import investigations, main, recordings
from app.cases import CaseService
from app.main import app

ABOUT = {"make": "FORD", "model": "FOCUS", "model_year": 2013, "part": "ENGINE"}


class FakeCases:
    """Answers like the case service."""

    def __init__(self, status="NEW", trail=()):
        self.answer = {"about": ABOUT | {"status": status}, "events": list(trail)}
        self.drafts = []

    def __call__(self, request):
        assert request.headers["authorization"].startswith("Basic ")
        assert request.url.path.startswith("/api/cases/7")
        if request.method == "GET":
            return httpx2.Response(200, json=self.answer)
        self.drafts.append(json.loads(request.content))
        return httpx2.Response(200, json={"draft": 1})


@pytest.fixture
def ask(monkeypatch):
    def send(cases: FakeCases, model=None):
        models = {"model": model, "guard": ScriptedModel()}
        settings = {"transport": httpx2.MockTransport(cases)}
        monkeypatch.setattr(investigations, "CaseService", lambda: CaseService(**settings))
        monkeypatch.setattr(investigations, "evidence_server", lambda: fake_server([]))
        monkeypatch.setattr(investigations, "models_for_the_service", lambda: models)
        monkeypatch.setattr(investigations, "embed", lambda failure: [0.5, len(failure)])
        return events(TestClient(app).post("/api/investigations/7"))

    return send


def test_the_draft_goes_to_the_case_service_and_the_page_gets_its_number(ask):
    cases = FakeCases()
    assert ask(cases, ScriptedModel(a_case()))[-1] == ("case", {"draft": 1})
    [draft] = cases.drafts
    assert draft["embedding"] == [0.5, len("The engine may stall.")]
    assert draft["content"]["case"]["failure"] == "The engine may stall."
    assert draft["content"]["run"].keys() == {"models", "calls", "tokens", "seconds", "dollars"}


def test_the_model_hears_why_the_last_draft_was_sent_back(ask):
    model = ScriptedModel(a_case())
    trail = [
        {"action": "WARNED", "note": None},
        {"action": "DRAFTED", "note": None},
        {"action": "SENT_BACK", "note": "Split by age"},
    ]
    ask(FakeCases("SENT_BACK", trail), model)
    assert "Split by age" in str(model.heard[-1])


@pytest.mark.parametrize(
    ("status", "answers", "result"),
    [
        ("NEW", [a_case()], "finished"),
        ("CLOSED", [], "refused"),
        ("NEW", [RuntimeError()] * 3, "failed"),
    ],
)
def test_the_alarm_can_count_how_every_investigation_ends(
    ask, monkeypatch, status, answers, result
):
    counted = []
    counter = SimpleNamespace(add=lambda number, about: counted.append((number, about)))
    monkeypatch.setattr(investigations, "investigations", counter)
    ask(FakeCases(status), ScriptedModel(*answers))
    assert counted == [(1, {"result": result})]


@pytest.mark.parametrize("status", ["DRAFTED", "OPENED", "CLOSED"])
def test_nothing_is_spent_on_a_case_that_waits_for_a_person_or_is_decided(ask, status):
    model, cases = ScriptedModel(), FakeCases(status)
    [(kind, _)] = ask(cases, model)
    assert kind == "failed" and not model.heard and not cases.drafts


def test_a_recording_is_shown_as_a_recording(ask, monkeypatch, tmp_path):
    draft = {"case": {"failure": "The engine may stall."}}
    recording = {
        "recorded": {"on": "2026-12-30", "note": ""},
        "events": [[0.0, "step", {"step": "look_up", "found": "Read 2"}], [0.1, "case", draft]],
    }
    (tmp_path / "2013-ford-focus-engine.json").write_text(json.dumps(recording))
    monkeypatch.setenv("RECORDINGS", str(tmp_path))
    cases = FakeCases()
    assert [kind for kind, _ in ask(cases)] == ["step", "case"]
    assert cases.drafts[0]["content"] == draft | {"recorded": recording["recorded"]}


def test_a_recording_plays_twice_as_fast_as_it_happened(monkeypatch):
    pauses = []

    async def sleep(seconds):
        pauses.append(seconds)

    async def play():
        steps = [[after, "step", {}] for after in (1, 5, 11)]
        return [kind async for kind, _ in recordings.play({"events": steps})]

    monkeypatch.setattr(recordings.asyncio, "sleep", sleep)
    assert asyncio.run(play()) == ["step"] * 3 and pauses == [0.5, 2, 3]


def test_no_recording_shows_a_number_that_belongs_to_a_person():
    """A customer, a phone and a vehicle. The number of a complaint is shorter: eight digits."""
    private = re.compile(r"\d{9,}|\d{3}\)?[-. ]\d{3}[-. ]\d{4}|\b[A-Z0-9]{17}\b|\S@\S")
    files = list((Path(__file__).parent.parent / "recordings").glob("*.json"))
    for path in files:
        draft = json.loads(path.read_text())["events"][-1][2]
        texts = [*draft["complaints"].values(), *draft["set_aside"].values()]
        assert not [found for text in texts for found in private.findall(text)], path.name
    assert len(files) == 20


def test_without_a_recording_the_page_says_so(ask, monkeypatch, tmp_path):
    monkeypatch.setenv("RECORDINGS", str(tmp_path))
    [(kind, data)] = ask(FakeCases())
    assert kind == "failed" and "no recording" in data["reason"]


def test_an_unknown_case_proves_that_all_services_reach_each_other(ask):
    """The check after each release asks for case 0. It must see the difference to a failure."""
    failed = [("failed", {"reason": "There is no such case"})]
    assert ask(lambda request: httpx2.Response(404)) == failed
    assert ask(lambda request: httpx2.Response(500)) != failed


@pytest.mark.parametrize("answer, expected", [(404, 200), (401, 503), (500, 503)])
def test_a_copy_gets_no_work_before_the_case_service_knows_it(monkeypatch, answer, expected):
    settings = {"transport": httpx2.MockTransport(lambda request: httpx2.Response(answer))}
    monkeypatch.setattr(main, "CaseService", lambda: CaseService(**settings))
    assert TestClient(app).get("/health/start").status_code == expected
