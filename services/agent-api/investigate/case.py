"""What goes into an investigation, and what comes out."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field
from pydantic.json_schema import SkipJsonSchema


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
    # Older drafts also listed recalls of another failure.
    same_failure: bool = True


class Doubt(BaseModel):
    """A choice from a list, because free text is where a planted instruction shows its effect."""

    reason: Literal[
        "parts wear out",
        "different failures mixed together",
        "written after a recall or news",
        "poor repair or wrong use",
        "annoying but not dangerous",
    ] = Field(
        description="Worn out: only if the vehicle has run more than 36000 miles. Different "
        "failures: quote drivers who report something else than your sentence. Poor repair or "
        "wrong use: it began after a repair, a change of the vehicle or a mistake of the driver"
    )
    quotes: list[Quote] = Field(description="1 to 3 quotes in which drivers say this themselves")


class Case(BaseModel):
    """A draft for a person. It never says that a vehicle is defective, and gives no verdict."""

    failure: str = Field(
        description="The most common failure in one sentence, in the words of a recall notice: "
        "the part, how it fails and what happened to these drivers. Do not name the vehicle, or "
        "who reported it. Add no cause and no danger that these drivers do not report."
    )
    evidence: list[Quote] = Field(description="3 to 6 quotes that show this failure")
    # The writer does not know the next two fields. Later steps fill them in.
    recalls: SkipJsonSchema[list[PastRecall]] = []
    unsaid: SkipJsonSchema[list[str]] = []
    doubts: list[Doubt] = Field(
        description="Reasons why this may not be a safety defect. Most cases have none or one"
    )


class Compared(BaseModel):
    campaign: str
    what_fails: str = Field(description="What fails according to this recall, in at most 10 words")
    same_failure: bool


class Comparison(BaseModel):
    recalls: list[Compared] = Field(description="Every recall of the list, in the same order")
