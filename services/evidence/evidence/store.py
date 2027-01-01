"""Reads the tables and the search index in Databricks."""

import json
import re
from datetime import date
from functools import cached_property

COMPLAINTS = """
WITH known AS (
  SELECT complaint_id, model_year, min(received_date) AS received, max(miles) AS miles,
         max(crash) AS crash, max(fire) AS fire, max(injured) AS injured, max(deaths) AS deaths,
         first(description) AS text
  FROM {catalog}.silver.complaints LEFT JOIN {catalog}.gold.suggested_parts USING (complaint_id)
  WHERE product_type = 'V' AND make = :make AND model = :model
    AND model_year BETWEEN :model_year - :years_around AND :model_year + :years_around
    AND (component_group = :part OR part = :part)
    AND received_date < :before
  GROUP BY complaint_id, model_year
)
"""

COUNTS = """
SELECT model_year, count(*) AS complaints,
       count_if(received >= add_months(:before, -12)) AS last_12_months,
       count_if(received >= add_months(:before, -24) AND received < add_months(:before, -12))
         AS year_before,
       count_if(received >= add_months(:before, -3)) AS last_3_months,
       count_if(crash) AS crashes, count_if(fire) AS fires,
       sum(injured) AS injured, sum(deaths) AS deaths
FROM known GROUP BY model_year ORDER BY model_year
"""

TEXTS = """
SELECT complaint_id, received, miles, crash, fire, injured,
       if(length(text) > :letters, left(text, :letters) || '…', text) AS text,
       count(*) OVER () AS matching
FROM known
WHERE :pattern = '' OR text RLIKE :pattern
ORDER BY received DESC, complaint_id
LIMIT :limit
"""

# The maker may have repaired the same failure in older cars only. The search by meaning cannot
# ask for a model without its year, so this looks it up, recalls of the same part first.
OTHER_YEARS = """
SELECT campaign, reported_date AS reported, parts, text
FROM {catalog}.gold.recall_documents
WHERE arrays_overlap(split(vehicles, ' '), split(:others, ' '))
  AND NOT array_contains(split(vehicles, ' '), :vehicle)
  AND reported_date < :before
ORDER BY array_contains(split(parts, '; '), :part) DESC, reported_date DESC
LIMIT :limit
"""
YEARS_APART = 5


def vehicle_word(make: str, model: str, model_year: int) -> str:
    """The word that stands for a vehicle in the search index, such as 2013_FORD_FOCUS."""
    return re.sub(r"[^A-Z0-9]+", "_", f"{model_year} {make} {model}".upper()).strip("_")


def pattern(words: list[str] | None) -> str:
    """Finds words that start like this. Special characters lose their meaning."""
    safe = [re.sub(r"[^a-z0-9 ]", ".", word.lower().strip()) for word in words or []]
    return rf"(?i)\b({'|'.join(word for word in safe if word)})" if any(safe) else ""


class DatabricksStore:
    def __init__(self, connect, warehouse_id: str, embed, catalog="workspace", letters=900):
        self.connect = connect
        self.warehouse_id = warehouse_id
        self.embed = embed
        self.catalog = catalog
        self.letters = letters

    @cached_property
    def workspace(self):
        """Signs in with the first question. So the server also starts when Databricks is away."""
        return self.connect()

    def query(self, statement: str, **values) -> list[dict]:
        """Values travel apart from the statement, so a value can never become a command."""
        from databricks.sdk.service.sql import StatementParameterListItem, StatementState

        types = {int: "INT", date: "DATE", str: "STRING"}
        answer = self.workspace.statement_execution.execute_statement(
            statement.format(catalog=self.catalog),
            self.warehouse_id,
            parameters=[
                StatementParameterListItem(name=k, value=str(v), type=types[type(v)])
                for k, v in values.items()
            ],
            wait_timeout="50s",
        )
        if answer.status.state != StatementState.SUCCEEDED:
            raise RuntimeError(f"Query {answer.status.state}: {answer.status.error}")
        names = [column.name for column in answer.manifest.schema.columns]
        return [dict(zip(names, row, strict=True)) for row in answer.result.data_array or []]

    def counts(self, make, model, model_year, part, before) -> list[dict]:
        return self.query(
            COMPLAINTS + COUNTS,
            make=make,
            model=model,
            model_year=model_year,
            years_around=2,
            part=part,
            before=before,
        )

    def complaints(self, make, model, model_year, part, before, words, limit):
        rows = self.query(
            COMPLAINTS + TEXTS,
            make=make,
            model=model,
            model_year=model_year,
            years_around=0,
            part=part,
            before=before,
            letters=self.letters,
            pattern=pattern(words),
            limit=limit,
        )
        return int(rows[0]["matching"]) if rows else 0, rows

    def other_years(self, make, model, model_year, part, before) -> list[dict]:
        years = range(model_year - YEARS_APART, model_year + YEARS_APART + 1)
        return self.query(
            OTHER_YEARS,
            others=" ".join(vehicle_word(make, model, year) for year in years),
            vehicle=vehicle_word(make, model, model_year),
            part=part,
            before=before,
            limit=5,
        )

    def recalls(self, failure, make, model, model_year, before, where) -> list[dict]:
        vehicle = vehicle_word(make, model, model_year)
        which = "vehicles LIKE" if where == "this vehicle" else "vehicles NOT LIKE"
        answer = self.workspace.vector_search_indexes.query_index(
            f"{self.catalog}.gold.recalls_index",
            columns=["campaign", "reported_date", "parts", "text"],
            query_text=failure,
            query_vector=self.embed(failure),
            query_type="HYBRID",
            filters_json=json.dumps({which: vehicle, "reported_date <": before.isoformat()}),
            num_results=5,
        )
        return [
            {"campaign": campaign, "reported": reported, "parts": parts, "text": text}
            for campaign, reported, parts, text, *_ in answer.result.data_array or []
        ]
