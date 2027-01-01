"""Takes the first 20 warnings from Databricks into the demonstration, which needs no account.

cd data
uv run --no-project --with databricks-sdk python demo_list.py <warehouse> > warnings.json

It rewrites the SQL file of the case service. It also prints the list for
services/agent-api/record.py, which records an investigation of each warning.
"""

import json
import sys
from datetime import date
from pathlib import Path

from databricks.sdk import WorkspaceClient

DEMO = Path(__file__).parents[1] / "services/case-service/src/main/resources/db/demo"
QUERY = """
SELECT make, model, model_year, component_group, month, place, round(score, 3) AS score,
  last_3_months, last_12_months, crashes, fires, injured,
  to_json(reasons) AS reasons, to_json(model_years) AS model_years,
  built, built_until, round(usual, 3) AS usual,
  investigation, investigation_opened, investigation_subject
FROM workspace.gold.warnings WHERE place <= 20 ORDER BY place
"""
FILE = """\
-- The first 20 real warnings of {month:%B %Y}, written by data/demo_list.py.
-- They let the page show something without any account. The import turns them into cases.
TRUNCATE warnings;
INSERT INTO warnings ({columns}) VALUES
{rows};
"""


def sql(value: str | None, kind: str) -> str:
    if value is None:
        return "NULL"
    return "'" + value.replace("'", "''") + "'" if kind in ("STRING", "DATE") else value


def main(warehouse: str):
    answer = WorkspaceClient().statement_execution.execute_statement(QUERY, warehouse)
    columns, rows = answer.manifest.schema.columns, answer.result.data_array
    names = [column.name for column in columns]
    kinds = [column.type_name.value for column in columns]
    written = []
    for row in rows:
        values = [sql(value, kind) for value, kind in zip(row, kinds, strict=True)]
        parts = [values[:12], values[12:14], values[14:]]
        written.append("    (" + ",\n     ".join(", ".join(part) for part in parts) + ")")
    text = FILE.format(
        month=date.fromisoformat(rows[0][names.index("month")]),
        columns=", ".join(names),
        rows=",\n".join(written),
    )
    (DEMO / "R__demo_warnings.sql").write_text(text, encoding="utf-8", newline="\n")
    first_four = ["make", "model", "model_year", "part"]
    print(json.dumps([dict(zip(first_four, row, strict=False)) for row in rows], indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
