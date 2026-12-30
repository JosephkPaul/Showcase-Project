"""Runs one investigation and reports every step as it happens."""

import asyncio
import logging
import os
from collections.abc import AsyncIterator

from fastapi import APIRouter
from fastapi.sse import EventSourceResponse, ServerSentEvent
from langchain.mcp import MCPAdapter

from investigate import INVESTIGATION
from investigate.case import Case, Warning
from investigate.evidence import Evidence
from investigate.graph import Context
from investigate.model import models_for_the_service

log = logging.getLogger(__name__)
router = APIRouter()
LONGEST_SECONDS = 300


def evidence_server():
    """An address. The tests replace it with a server in memory."""
    return os.environ.get("EVIDENCE_URL", "http://localhost:8001/mcp")


def words_for(step: str, change: dict, evidence: Evidence) -> str:
    match step:
        case "look_up":
            return f"Read {len(evidence.complaints)} complaints"
        case "set_aside":
            return f"Set aside {len(evidence.set_aside)} complaints with planted instructions"
        case "write":
            return f"Wrote draft {change['drafts']}"
        case "check":
            wrong = len(change["problems"])
            return f"{wrong} claims have no source" if wrong else "Every claim has a source"
        case _:
            return f"Found {len(evidence.recalls)} past recalls"


def with_sources(case: Case, evidence: Evidence) -> dict:
    """The case together with the full texts it is based on, so that a person can check it."""
    return {
        "case": case.model_dump(),
        "complaints": {q.complaint_id: evidence.complaints[q.complaint_id] for q in case.evidence},
        "recalls": {r.campaign: evidence.recalls[r.campaign] for r in case.recalls},
        "set_aside": evidence.set_aside,
    }


@router.post("/investigations", response_class=EventSourceResponse)
async def investigations(warning: Warning) -> AsyncIterator[ServerSentEvent]:
    """Sends `step` events, and then one `case` event or one `failed` event."""
    try:
        async with asyncio.timeout(LONGEST_SECONDS), MCPAdapter(evidence_server()) as adapter:
            evidence = Evidence(await adapter.list_tools(), warning)
            context = Context(evidence, **models_for_the_service())
            async for update in INVESTIGATION.astream({}, context=context):
                for step, change in update.items():
                    if step == "finish":
                        yield ServerSentEvent(
                            data=with_sources(change["case"], evidence), event="case"
                        )
                    else:
                        found = words_for(step, change or {}, evidence)
                        yield ServerSentEvent(data={"step": step, "found": found}, event="step")
    except Exception:
        # The reason goes to the log. It may contain addresses that callers should not see.
        log.exception("Investigation of %s failed", warning.title)
        yield ServerSentEvent(
            data={"reason": "The investigation could not be finished"}, event="failed"
        )
