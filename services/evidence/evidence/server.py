"""The only way for an agent to reach the data: three tools that can read and cannot change."""

from datetime import date
from typing import Annotated, Literal

from mcp.server import MCPServer
from pydantic import BaseModel, Field

MOST_COMPLAINTS = 30


class YearCount(BaseModel):
    model_year: int
    complaints: int
    last_12_months: int
    year_before: int
    last_3_months: int
    crashes: int
    fires: int
    injured: int
    deaths: int


class Counts(BaseModel):
    by_model_year: list[YearCount]


class Complaint(BaseModel):
    complaint_id: str
    received: date
    miles: int | None
    crash: bool
    fire: bool
    injured: int
    text: str


class Complaints(BaseModel):
    matching: int = Field(description="How many complaints fit, including those not shown")
    complaints: list[Complaint]


class Recall(BaseModel):
    campaign: str
    reported: date
    parts: str
    text: str


class Recalls(BaseModel):
    recalls: list[Recall]


Make = Annotated[str, Field(description="Such as FORD")]
Model = Annotated[str, Field(description="Such as FOCUS")]
ModelYear = Annotated[int, Field(description="Such as 2013")]
Part = Annotated[str, Field(description="The part group, such as SERVICE BRAKES")]
Before = Annotated[date, Field(description="Only what was known before this day")]
Words = Annotated[
    list[str] | None,
    Field(
        description="Only complaints with at least one of these words, such as ['stall', 'died']"
    ),
]
Limit = Annotated[int, Field(ge=1, le=MOST_COMPLAINTS)]


def build_server(store) -> MCPServer:
    """`store` reads the data. See `DatabricksStore`."""
    server = MCPServer(
        "recall-radar-evidence",
        instructions="Public data of the US road safety agency NHTSA. Complaints are unverified.",
        log_level="WARNING",
    )

    @server.tool()
    def count_complaints(
        make: Make, model: Model, model_year: ModelYear, part: Part, before: Before
    ) -> Counts:
        """Counts the complaints about one part of a vehicle, and of the model years around it."""
        return Counts(by_model_year=store.counts(make, model, model_year, part, before))

    @server.tool()
    def read_complaints(
        make: Make,
        model: Model,
        model_year: ModelYear,
        part: Part,
        before: Before,
        words: Words = None,
        limit: Limit = 10,
    ) -> Complaints:
        """Reads what drivers wrote about one part of a vehicle, newest first."""
        matching, rows = store.complaints(make, model, model_year, part, before, words, limit)
        return Complaints(matching=matching, complaints=rows)

    @server.tool()
    def find_recalls(
        failure: Annotated[
            str,
            Field(
                description="One sentence in the words of a recall notice: the part, how it "
                "fails and what can happen. Do not name the vehicle.",
                max_length=500,
            ),
        ],
        make: Make,
        model: Model,
        model_year: ModelYear,
        part: Part,
        before: Before,
        where: Annotated[
            Literal["this vehicle", "same model, other years", "other vehicles"],
            Field(
                description="Recalls of this vehicle, or the newest ones of the same model that "
                "do not cover this year, or similar failures on other vehicles"
            ),
        ] = "this vehicle",
    ) -> Recalls:
        """Finds past recalls that describe a failure like this one, most similar first."""
        if where == "same model, other years":
            return Recalls(recalls=store.other_years(make, model, model_year, part, before))
        return Recalls(recalls=store.recalls(failure, make, model, model_year, before, where))

    return server
