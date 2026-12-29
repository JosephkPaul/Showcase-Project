"""The case as we first planned it, with a verdict of the language model. The comparison showed that
the verdict is worth nothing, so the service does not ask for it. The tests still do."""

from typing import Literal

from pydantic import Field

from investigate.case import Case


class CaseWithGuess(Case):
    advice: Literal["investigate", "already recalled", "wait"] = Field(
        description="'already recalled' only if a recall of this vehicle covers the same failure. "
        "'wait' if the complaints do not show one clear failure"
    )
    chance: int = Field(
        ge=0,
        le=100,
        description="Your estimate in percent: will the maker recall this part of this vehicle "
        "within 12 months? On average it happens for 17 of 100 such warnings",
    )
