"""Runs one investigation and reports every step as it happens."""

import asyncio
import logging
import os
from collections.abc import AsyncIterator
from statistics import median_low

from fastapi import APIRouter
from fastapi.sse import EventSourceResponse, ServerSentEvent
from langchain.mcp import MCPAdapter
from opentelemetry import metrics

from app import recordings
from app.cases import CaseService, as_warning, last_note
from app.meaning import embed
from investigate import INVESTIGATION
from investigate.case import Case, Warning
from investigate.evidence import Evidence
from investigate.graph import Context
from investigate.model import models_for_the_service
from investigate.usage import Usage

log = logging.getLogger(__name__)
router = APIRouter()
LONGEST_SECONDS = 300

# Two numbers that no library can know. They go nowhere until deploy/monitoring.yml starts.
numbers = metrics.get_meter("recall-radar")
investigations = numbers.create_counter("investigations")
dollars = numbers.create_counter("investigations.cost", unit="USD")
# Start at zero, so that the very first failure is a change too.
dollars.add(0)
for result in ("finished", "refused", "failed"):
    investigations.add(0, {"result": result})


class Refused(Exception):
    """The reason may be shown to the person."""


def evidence_server():
    """An address. The tests replace it with a server in memory."""
    return os.environ.get("EVIDENCE_URL", "http://localhost:8001/mcp")


def words_for(step: str, change: dict, evidence: Evidence) -> str:
    match step:
        case "look_up":
            return f"Read {len(evidence.complaints)} complaints"
        case "set_aside":
            return f"Set aside because of planted instructions: {len(evidence.set_aside)}"
        case "write":
            return f"Wrote draft {change['drafts']}"
        case "check":
            wrong = len(change["problems"])
            return f"Problems with the quotes: {wrong}" if wrong else "Every quote is real"
        case "shorten":
            return "Took the claims without a source out of the sentence"
        case "prove":
            wrong = len(change["case"].unsaid)
            return f"Claims that no driver makes: {wrong}" if wrong else "Every claim has a source"
        case _:
            same = len(change["case"].recalls)
            return f"Found {len(evidence.recalls)} past recalls, {same} of them for this failure"


def in_numbers(evidence: Evidence) -> dict:
    """What all drivers together filled in. A person can judge wear and danger with it, without
    believing a model."""
    facts = [evidence.facts[number] for number in evidence.complaints]
    miles = [fact["miles"] for fact in facts if fact["miles"]]
    return {
        "complaints": len(facts),
        "crashes": sum(bool(fact["crash"]) for fact in facts),
        "fires": sum(bool(fact["fire"]) for fact in facts),
        "with_miles": len(miles),
        "median_miles": median_low(miles) if miles else None,
    }


def with_sources(case: Case, counts: dict, evidence: Evidence) -> dict:
    """The case together with the full texts it is based on, so that a person can check it."""
    quotes = [*case.evidence, *[quote for doubt in case.doubts for quote in doubt.quotes]]
    numbers = dict.fromkeys(quote.complaint_id for quote in quotes)
    return {
        "case": case.model_dump(),
        "complaints": {number: evidence.complaints[number] for number in numbers},
        "facts": {number: evidence.facts[number] for number in numbers},
        "read": in_numbers(evidence),
        "years": counts["by_model_year"],
        "recalls": {r.campaign: evidence.recalls[r.campaign] for r in case.recalls},
        "set_aside": evidence.set_aside,
    }


async def investigate(
    warning: Warning, note: str = "", server=None
) -> AsyncIterator[tuple[str, dict]]:
    """Yields `step` events, and then one `case` event."""
    usage = Usage()
    async with asyncio.timeout(LONGEST_SECONDS), MCPAdapter(server or evidence_server()) as adapter:
        evidence = Evidence(await adapter.list_tools(), warning)
        context = Context(evidence, **models_for_the_service(), note=note)
        config, state = {"callbacks": [usage]}, {}
        async for update in INVESTIGATION.astream({}, context=context, config=config):
            for step, change in update.items():
                state |= change or {}
                yield "step", {"step": step, "found": words_for(step, change or {}, evidence)}
        dollars.add(usage.dollars)
        sources = with_sources(state["case"], state["counts"], evidence)
        yield "case", sources | {"run": usage.summary()}


async def investigate_case(number: int) -> AsyncIterator[tuple[str, dict]]:
    """Leaves the draft with the case service, and only tells its number."""
    async with CaseService() as cases:
        found = await cases.read(number)
        if not found:
            raise Refused("There is no such case")
        if found["about"]["status"] not in ("NEW", "SENT_BACK"):
            raise Refused("This case already has a draft or a decision")
        warning = as_warning(found["about"])
        if recordings.folder():
            recording = recordings.find(warning)
            if not recording:
                raise Refused(
                    "There is no recording of this case. It needs a sign-in to Databricks"
                )
            events = recordings.play(recording)
        else:
            events = investigate(warning, last_note(found["events"]))
        async for kind, data in events:
            if kind == "case":
                meaning = await asyncio.to_thread(embed, data["case"]["failure"])
                data = {"draft": await cases.add_draft(number, data, meaning)}
            yield kind, data


async def as_events(events: AsyncIterator[tuple[str, dict]]) -> AsyncIterator[ServerSentEvent]:
    """Adds a `failed` event if something goes wrong."""
    try:
        async for kind, data in events:
            yield ServerSentEvent(data=data, event=kind)
        investigations.add(1, {"result": "finished"})
    except Refused as reason:
        investigations.add(1, {"result": "refused"})
        yield ServerSentEvent(data={"reason": str(reason)}, event="failed")
    except Exception:
        # The reason goes to the log. It may contain addresses that callers should not see.
        log.exception("An investigation failed")
        investigations.add(1, {"result": "failed"})
        reason = "The investigation could not be finished"
        yield ServerSentEvent(data={"reason": reason}, event="failed")


@router.post("/api/investigations/{number}", response_class=EventSourceResponse)
async def for_a_case(number: int) -> AsyncIterator[ServerSentEvent]:
    """For the page. nginx lets only people through who are signed in."""
    async for event in as_events(investigate_case(number)):
        yield event


@router.post("/investigations", response_class=EventSourceResponse)
async def for_any_warning(warning: Warning) -> AsyncIterator[ServerSentEvent]:
    """For trying it out on this computer. It saves nothing, and nginx does not know it."""
    async for event in as_events(investigate(warning)):
        yield event
