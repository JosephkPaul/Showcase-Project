"""Real investigations, recorded once, so that the page can be shown without any account."""

import asyncio
import json
import os
from collections.abc import AsyncIterator
from pathlib import Path

from investigate.case import Warning

# A recording is shown a little faster than it happened.
SPEED = 2


def folder() -> Path | None:
    """If there is one, nothing is asked and only recordings are shown."""
    place = os.environ.get("RECORDINGS", "off")
    return None if place == "off" else Path(place)


def file_for(warning: Warning) -> str:
    words = f"{warning.model_year} {warning.make} {warning.model} {warning.part}"
    return "-".join("".join(c if c.isalnum() else " " for c in words.lower()).split()) + ".json"


async def play(recording: dict) -> AsyncIterator[tuple[str, dict]]:
    before = 0
    for after, kind, data in recording["events"]:
        await asyncio.sleep((after - before) / SPEED)
        before = after
        if kind == "case":
            # The mark stays with the draft for ever, so nobody takes it for a live result.
            data = data | {"recorded": recording["recorded"]}
        yield kind, data


def find(warning: Warning) -> dict | None:
    path = folder() / file_for(warning)
    return json.loads(path.read_text()) if path.exists() else None
