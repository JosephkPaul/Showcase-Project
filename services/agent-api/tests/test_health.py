import socket
import time

import pytest
from fastapi.testclient import TestClient
from testcontainers.community.postgres import PostgresContainer

from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture(scope="module")
def database_url():
    with PostgresContainer("pgvector/pgvector:pg17", driver=None) as postgres:
        yield postgres.get_connection_url()


@pytest.fixture
def silent_server():
    """Accepts connections but never answers, like an overloaded database."""
    with socket.create_server(("127.0.0.1", 0)) as server:
        yield f"postgresql://user@127.0.0.1:{server.getsockname()[1]}/db"


def test_live_does_not_need_a_database(client, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)

    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "UP"}


def test_ready_when_the_database_answers(client, monkeypatch, database_url):
    monkeypatch.setenv("DATABASE_URL", database_url)

    assert client.get("/health/ready").status_code == 200


def test_not_ready_when_the_database_is_down(client, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:hidden@127.0.0.1:1/db")

    response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"detail": "Database not reachable"}


def test_gives_up_quickly_when_the_database_is_silent(
    client, monkeypatch, silent_server
):
    monkeypatch.setenv("DATABASE_URL", silent_server)

    started = time.monotonic()

    assert client.get("/health/ready").status_code == 503
    assert time.monotonic() - started < 5


def test_not_ready_without_a_database_address(client, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)

    assert client.get("/health/ready").status_code == 503
