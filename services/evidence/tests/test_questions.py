"""The real questions to the tables, in a small Spark with invented rows.

The agents are tested on past warnings. If they could see one complaint from the day of the warning
or later, this test would be worth nothing. So most rows here lie right beside a border.
"""

from datetime import date

import pytest
from pyspark.sql import SparkSession

from evidence.store import DatabricksStore

DAY = date(2024, 7, 1)
CAR = ("FORD", "FOCUS", 2013, "ENGINE")


@pytest.fixture(scope="module")
def spark(tmp_path_factory):
    session = (
        SparkSession.builder.master("local[1]")
        .config("spark.sql.shuffle.partitions", 1)
        .config("spark.sql.warehouse.dir", str(tmp_path_factory.mktemp("warehouse")))
        .config("spark.ui.enabled", False)
        .getOrCreate()
    )
    for name in ("silver", "gold"):
        session.sql(f"CREATE DATABASE {name}")
    yield session
    session.stop()


@pytest.fixture
def store(spark):
    class SparkStore(DatabricksStore):
        """Databricks answers with texts, and Spark with real values. The questions are the same."""

        def query(self, statement, **values):
            rows = spark.sql(statement.format(catalog=self.catalog), args=values).collect()
            return [row.asDict() for row in rows]

    def save(name, rows, columns):
        spark.createDataFrame(rows, columns).write.mode("overwrite").saveAsTable(name)

    store = SparkStore(None, "", None, catalog="spark_catalog", letters=40)
    store.save = save
    return store


def complaint(number, received=date(2024, 6, 1), year=2013, part="ENGINE", text="", **changes):
    row = {
        **dict(product_type="V", make="FORD", model="FOCUS", crash=False, fire=False),
        **dict(miles=None, injured=0, deaths=0, complaint_id=number, received_date=received),
        **dict(model_year=year, component_group=part, description=text),
    }
    return row | changes


def write(store, complaints, suggested=()):
    columns = """complaint_id STRING, received_date DATE, model_year INT, component_group STRING,
        description STRING, product_type STRING, make STRING, model STRING, crash BOOLEAN,
        fire BOOLEAN, miles INT, injured INT, deaths INT"""
    store.save("silver.complaints", complaints, columns)
    store.save("gold.suggested_parts", list(suggested), "complaint_id STRING, part STRING")


def read(store, words=None, limit=9):
    matching, rows = store.complaints(*CAR, DAY, words, limit)
    return matching, [row["complaint_id"] for row in rows]


def test_nobody_sees_what_came_on_this_day_or_later(store):
    days = {"before": date(2024, 6, 30), "this day": DAY, "later": date(2024, 7, 2)}
    write(store, [complaint(name, day) for name, day in days.items()])
    assert read(store) == (1, ["before"])
    assert [row["complaints"] for row in store.counts(*CAR, DAY)] == [1]


def test_the_counts_start_and_end_on_the_right_day(store):
    days = [
        *[date(2024, 4, 1), date(2024, 3, 31)],  # Three months ago, and one day more.
        *[date(2023, 7, 1), date(2023, 6, 30)],  # One year,
        *[date(2022, 7, 1), date(2022, 6, 30)],  # and two years.
    ]
    write(store, [complaint(str(number), day) for number, day in enumerate(days)])
    [row] = store.counts(*CAR, DAY)
    names = ["last_3_months", "last_12_months", "year_before", "complaints"]
    assert [row[name] for name in names] == [1, 3, 2, 6]


def test_a_complaint_counts_once_with_everything_that_happened(store):
    # A complaint about two parts has two rows, and not every row knows everything.
    first = complaint("1", part="ENGINE", crash=True, injured=2)
    write(
        store,
        [
            *[first, first | {"fire": True, "deaths": 1, "miles": 500}],
            complaint("2", crash=True, injured=1),
        ],
    )
    [row] = store.counts(*CAR, DAY)
    names = ["complaints", "crashes", "fires", "injured", "deaths"]
    assert [row[name] for name in names] == [2, 2, 1, 3, 1]


def test_only_this_part_of_this_vehicle(store):
    strangers = [
        complaint("tire", product_type="T"),
        complaint("other make", make="OPEL"),
        complaint("other model", model="FIESTA"),
        complaint("other part", part="SEATS"),
        complaint("other year", year=2012),
    ]
    # The driver did not name the part, and our text model did.
    unknown = [complaint(name, part="UNKNOWN OR OTHER") for name in ("engine", "seats", "nobody")]
    write(store, [*strangers, *unknown], [("engine", "ENGINE"), ("seats", "SEATS")])
    assert read(store) == (1, ["engine"])


def test_the_counts_show_two_years_before_and_after(store):
    write(store, [complaint(str(year), year=year) for year in range(2009, 2018)])
    years = [row["model_year"] for row in store.counts(*CAR, DAY)]
    assert years == [2011, 2012, 2013, 2014, 2015]


def test_the_newest_complaints_come_first_and_the_rest_is_counted(store):
    days = {"old": date(2024, 1, 1), "new": date(2024, 6, 2), "b": date(2024, 6, 1)}
    write(store, [complaint(n, day) for n, day in days.items()] + [complaint("a", days["b"])])
    assert read(store, limit=3) == (4, ["new", "a", "b"])


def test_words_are_found_where_they_begin(store):
    texts = {"yes": "It STALLED on the road", "no": "I had it installed", "part": "A new part"}
    write(store, [complaint(name, text=text) for name, text in texts.items()])
    assert read(store, ["stall"]) == (1, ["yes"])
    assert read(store, ["stall", "new p"]) == (2, ["part", "yes"])


def test_a_long_story_is_cut(store):
    write(store, [complaint("long", text="x" * 41), complaint("short", text="y" * 40)])
    _, rows = store.complaints(*CAR, DAY, None, 9)
    assert [row["text"] for row in rows] == ["x" * 40 + "…", "y" * 40]


def test_recalls_of_other_years_of_this_model(store):
    def recall(name, years, day=date(2024, 1, 1), parts="ENGINE", model="FORD_FOCUS"):
        return name, day, parts, "text", " ".join(f"{year}_{model}" for year in years)

    rows = [
        recall("newest", [2014], date(2024, 6, 30)),
        recall("older", [2008, 2009]),
        recall("other part", [2014], date(2024, 6, 1), parts="SEATS"),
        recall("two parts", [2018], date(2023, 1, 1), parts="BRAKES; ENGINE"),
        recall("this year too", [2012, 2013]),
        recall("too far away", [2007, 2019]),
        recall("other model", [2014], model="FORD_FOCUS_ST"),
        recall("this day", [2014], DAY),
    ]
    columns = "campaign STRING, reported_date DATE, parts STRING, text STRING, vehicles STRING"
    store.save("gold.recall_documents", rows, columns)
    found = [row["campaign"] for row in store.other_years(*CAR, DAY)]
    assert found == ["newest", "older", "two parts", "other part"]
    more = [recall(f"more {number}", [2014]) for number in range(9)]
    store.save("gold.recall_documents", more, columns)
    assert len(store.other_years(*CAR, DAY)) == 5
