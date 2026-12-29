"""What goes into an investigation, and what comes out."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class Warning(BaseModel):
    """One line of the monthly list: this part of this vehicle looks suspicious."""

    make: str = Field(max_length=50)
    model: str = Field(max_length=50)
    model_year: int = Field(ge=1950, le=2100)
    part: str = Field(max_length=100)
    before: date = Field(description="Only what was known before this day may be used")

    @property
    def title(self) -> str:
        return f"{self.model_year} {self.make} {self.model}, {self.part}"


class Quote(BaseModel):
    complaint_id: str
    words: str = Field(
        description="One unbroken passage of 5 to 30 words, copied letter by letter from this "
        "complaint. Never join two passages with '...'"
    )


class PastRecall(BaseModel):
    campaign: str
    same_failure: bool = Field(description="True only if this recall describes the same failure")
    why: str = Field(description="One short sentence")


class Case(BaseModel):
    """A draft for a person. It never says that a vehicle is defective."""

    failure: str = Field(
        description="The most common failure in one sentence, in the words of a recall notice: "
        "the part, how it fails and what can happen. Do not name the vehicle."
    )
    evidence: list[Quote] = Field(description="3 to 6 quotes that show this failure")
    recalls: list[PastRecall] = Field(description="Past recalls worth knowing. May be empty.")
    doubts: list[str] = Field(
        description="1 to 3 reasons why this may not be a safety defect, such as wear, different "
        "failures mixed together, or a wave of complaints after news"
    )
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
