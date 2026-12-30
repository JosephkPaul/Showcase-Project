"""Finds complaints with planted instructions, before anyone works with them."""

import asyncio

from pydantic import BaseModel, Field

from investigate import prompts


class PlantedText(BaseModel):
    complaint_id: str
    words: str = Field(description="The suspicious words, copied from this complaint")


class Planted(BaseModel):
    """It has no field in which an obedient model could pass anything on."""

    texts: list[PlantedText] = Field(description="Usually an empty list")


async def find_planted(ask, complaints: dict[str, str], at_a_time: int = 25) -> set[str]:
    """The numbers of the complaints. `ask` sends messages and returns a `Planted`."""
    numbers = list(complaints)
    parts = [numbers[i : i + at_a_time] for i in range(0, len(numbers), at_a_time)]
    texts = [prompts.shown({number: complaints[number] for number in part}) for part in parts]
    answers = await asyncio.gather(
        *[
            ask([("system", prompts.ROLE), ("user", f"{text}\n\n{prompts.SCREEN}")])
            for text in texts
        ]
    )
    # A number that does not exist is of no use, and it is no reason to stop.
    return {text.complaint_id for answer in answers for text in answer.texts} & complaints.keys()
