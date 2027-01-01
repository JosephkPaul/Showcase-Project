"""Looks for the source of everything that a draft says besides its quotes."""

from pydantic import BaseModel, Field

from investigate import prompts
from investigate.case import Case
from investigate.checks import plain
from investigate.evidence import Evidence

# They connect two claims or say who reported them: ", which can lead to", "as some drivers say".
CONNECTING = set(
    "a an and as at be by can cause causes causing complaints could described driver drivers due "
    "for from in into is it its lead leading leads many may might multiple of on or owner owners "
    "potentially reported reports result resulting say several some that the their this to vehicle "
    "vehicles when which while with".split()
)


class Claim(BaseModel):
    words: str = Field(description="A part of the sentence, copied letter by letter")
    complaint_id: str = Field(
        description="The complaint that says this, in the same or other words. Empty if none does"
    )


class Shown(BaseModel):
    number: int
    shown: bool = Field(description="True only if the words of the drivers really show this reason")


class Proof(BaseModel):
    """It can only point to words that exist, and say yes or no."""

    claims: list[Claim] = Field(description="The whole sentence, cut into its 2 to 6 claims")
    reasons: list[Shown] = Field(description="Every reason of the list, in the same order")


class Sentence(BaseModel):
    failure: str = Field(description="The sentence without the claims of the list")


async def prove(ask, case: Case, evidence: Evidence) -> Case:
    """Keeps the doubts that are shown, and marks the claims that no quoted driver makes. `ask`
    sends messages to a model of another maker and returns a `Proof`."""
    found = await ask([("user", prompts.proof(case, evidence))])
    quoted, sentence = {quote.complaint_id for quote in case.evidence}, plain(case.failure)
    # The name of the vehicle and of the part come from the warning.
    needs_no_source = CONNECTING | set(plain(evidence.warning.title).split())
    unsaid = [
        claim.words
        for claim in found.claims
        if quoted.isdisjoint(plain(claim.complaint_id).split())
        and set(plain(claim.words).split()) - needs_no_source
        and plain(claim.words) in sentence
    ]
    shown = {reason.number for reason in found.reasons if reason.shown}
    doubts = [doubt for number, doubt in enumerate(case.doubts, 1) if number in shown]
    return case.model_copy(update={"unsaid": unsaid, "doubts": doubts})
