"""The agents work for the case service. They can read a case and add a draft, nothing else."""

import os
from datetime import date

import httpx2

from investigate.case import Warning


class CaseService(httpx2.AsyncClient):
    def __init__(self, **settings):
        address = os.environ.get("CASES_URL", "http://localhost:8080")
        password = os.environ.get("AGENT_PASSWORD", "")
        super().__init__(base_url=address, auth=("agents", password), timeout=10, **settings)

    async def read(self, number: int) -> dict | None:
        response = await self.get(f"/api/cases/{number}")
        if response.status_code == 404:
            return None
        return response.raise_for_status().json()

    async def add_draft(self, number: int, content: dict, embedding: list[float]) -> int:
        draft = {"content": content, "embedding": embedding}
        response = await self.post(f"/api/cases/{number}/drafts", json=draft)
        return response.raise_for_status().json()["draft"]


def as_warning(about: dict) -> Warning:
    fields = {name: about[name] for name in ("make", "model", "model_year", "part")}
    return Warning(**fields, before=date.today())


def last_note(events: list[dict]) -> str:
    """What the person wanted who sent the last draft back."""
    return events[-1]["note"] if events and events[-1]["action"] == "SENT_BACK" else ""
