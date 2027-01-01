from datetime import date

import anyio
import pytest
from mcp import Client
from mcp.types import TextContent

from evidence.server import build_server
from evidence.store import DatabricksStore, pattern, vehicle_word

VEHICLE = {"make": "FORD", "model": "FOCUS", "model_year": 2013}
KNOWN = {"part": "ENGINE", "before": "2024-07-01"}


class FakeStore:
    """Remembers what it was asked."""

    def __init__(self):
        self.asked = []

    def counts(self, *asked):
        self.asked.append(asked)
        names = ["complaints", "last_12_months", "year_before", "last_3_months"]
        names += ["crashes", "fires", "injured", "deaths"]
        # The database sends every value as text.
        return [{"model_year": "2013"} | dict.fromkeys(names, "4")]

    def complaints(self, *asked):
        self.asked.append(asked)
        row = {"complaint_id": "11", "received": "2024-05-02", "miles": None, "crash": "false"}
        return 40, [row | {"fire": "true", "injured": "0", "text": "It stalled."}]

    def recalls(self, *asked):
        self.asked.append(asked)
        return [{"campaign": "24V001000", "reported": "2024-01-05", "parts": "ENGINE", "text": "x"}]

    def other_years(self, *asked):
        self.asked.append(asked)
        return []


def call(store, tool, **arguments):
    async def run():
        async with Client(build_server(store)) as client:
            return await client.call_tool(tool, arguments)

    return anyio.run(run)


def test_there_are_only_tools_that_read():
    async def names():
        async with Client(build_server(FakeStore())) as client:
            return [tool.name for tool in (await client.list_tools()).tools]

    assert anyio.run(names) == ["count_complaints", "read_complaints", "find_recalls"]


def test_text_from_the_database_becomes_real_numbers_and_dates():
    counts = call(FakeStore(), "count_complaints", **VEHICLE, **KNOWN).structured_content
    assert counts["by_model_year"][0]["last_12_months"] == 4
    found = call(FakeStore(), "read_complaints", **VEHICLE, **KNOWN).structured_content
    assert found["matching"] == 40
    assert found["complaints"][0]["fire"] is True
    assert found["complaints"][0]["crash"] is False


def test_the_day_reaches_the_store_so_that_nothing_later_is_shown():
    store = FakeStore()
    asked = {**VEHICLE, **KNOWN, "failure": "The engine may stall."}
    call(store, "find_recalls", **asked)
    failure, *vehicle, before, where = store.asked[0]
    assert (failure, before, where) == ("The engine may stall.", date(2024, 7, 1), "this vehicle")
    call(store, "find_recalls", **asked, where="same model, other years")
    assert store.asked[1] == ("FORD", "FOCUS", 2013, "ENGINE", date(2024, 7, 1))


@pytest.mark.parametrize("wrong", [{"limit": 500}, {"before": "tomorrow"}])
def test_a_wrong_argument_never_reaches_the_store(wrong):
    store = FakeStore()
    result = call(store, "read_complaints", **VEHICLE, **(KNOWN | wrong))
    assert result.is_error and not store.asked


def test_an_error_in_the_store_shows_no_details():
    class Broken(FakeStore):
        def counts(self, *asked):
            raise RuntimeError("secret address")

    result = call(Broken(), "count_complaints", **VEHICLE, **KNOWN)
    assert result.is_error
    assert isinstance(result.content[0], TextContent)
    assert "secret" not in result.content[0].text


def test_search_words_cannot_change_the_pattern():
    assert pattern(["stall", "Shut off"]) == r"(?i)\b(stall|shut off)"
    assert pattern(["a|b)", ""]) == r"(?i)\b(a.b.)"
    assert pattern(None) == pattern(["  "]) == ""


def test_the_vehicle_word_is_the_one_in_the_index():
    assert vehicle_word("MERCEDES BENZ", "C-CLASS", 2015) == "2015_MERCEDES_BENZ_C_CLASS"


def test_other_years_are_five_years_before_and_after_but_not_the_vehicle_itself():
    class Store(DatabricksStore):
        def query(self, statement, **values):
            return values

    asked = Store(None, "", None).other_years("RAM", "1500", 2020, "STEERING", date(2024, 7, 1))
    others = asked["others"].split()
    assert (others[0], others[-1], len(others)) == ("2015_RAM_1500", "2025_RAM_1500", 11)
    assert asked["vehicle"] == "2020_RAM_1500" and asked["part"] == "STEERING"
