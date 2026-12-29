import importlib

import pytest
from starlette.testclient import TestClient

HELLO = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "test", "version": "1"},
    },
}


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("DATABRICKS_WAREHOUSE_ID", "none")
    monkeypatch.setenv("ALLOWED_HOSTS", "evidence:8001")
    monkeypatch.setattr("evidence.embed.question_embedder", lambda folder: None)
    return importlib.import_module("evidence.main").app


def test_only_calls_to_the_known_host_are_answered(app):
    accept = {"Accept": "application/json, text/event-stream"}
    with TestClient(app, base_url="http://evidence:8001") as client:
        assert client.get("/health/live").json() == {"status": "UP"}
        assert client.post("/mcp", json=HELLO, headers=accept).status_code == 200
        stranger = accept | {"Host": "attacker.example"}
        assert client.post("/mcp", json=HELLO, headers=stranger).status_code == 421
