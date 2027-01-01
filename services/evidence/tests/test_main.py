import importlib
import sys

import anyio
import pytest
from mcp import Client, StdioServerParameters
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


def test_an_assistant_on_this_computer_can_start_the_server_itself():
    """It needs no sign-in to say which tools it has. The first question needs one."""
    program = StdioServerParameters(
        command=sys.executable,
        args=["-m", "evidence"],
        env={"DATABRICKS_WAREHOUSE_ID": "none"},
    )

    async def names():
        async with Client(program) as assistant:
            return [tool.name for tool in (await assistant.list_tools()).tools]

    assert anyio.run(names) == ["count_complaints", "read_complaints", "find_recalls"]
