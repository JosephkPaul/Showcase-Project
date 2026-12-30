"""Test cases from real history: past warnings, and whether a recall followed."""

import pandas as pd

from investigate.case import Warning

# The training data of the language model ends in June 2024, so it cannot know these recalls.
CHOOSE = ("2024-07-01", "2025-01-01")
FINAL = ("2025-01-01", "2026-01-01")

WARNINGS = """
SELECT make, model, model_year, component_group AS part, add_months(month, 1) AS before,
       score, coalesce(months_to_recall <= 12, false) AS recalled
FROM {catalog}.gold.replay_alerts
WHERE month >= '{start}' AND month < '{end}' AND {which}
QUALIFY row_number() OVER (PARTITION BY make, model, model_year, component_group
                           ORDER BY month) = 1
ORDER BY make, model, model_year, part
"""

# What the maker said about this part in the 12 months after the warning.
ANSWERS = """
SELECT drafts.*, concat_ws('\n', collect_set(concat_ws(' ', defect, consequence))) AS answer
FROM drafts JOIN {catalog}.silver.recalls r
  ON r.make = drafts.make AND r.model = drafts.model AND r.model_year = drafts.model_year
  AND r.component_group = part AND r.product_type = 'V'
  AND reported_date >= before AND reported_date < add_months(before, 12)
GROUP BY ALL
"""


def load_cases(spark, catalog: str, part: str, size: int) -> pd.DataFrame:
    """To choose, a mix with many recalls, because they are rare and tell the most. For the final
    test, every warning of our model, just as an investigator would have received them."""
    start, end = CHOOSE if part == "choose" else FINAL
    which = "way <> 'chance'" if part == "choose" else "way = 'model'"
    names = {"catalog": catalog, "start": start, "end": end, "which": which}
    cases = spark.sql(WARNINGS.format(**names)).toPandas()
    if part == "choose":
        return mixed(cases, size)
    return cases.sample(min(size, len(cases)), random_state=0).reset_index(drop=True)


def mixed(cases: pd.DataFrame, size: int, recalled_share: float = 0.4) -> pd.DataFrame:
    recalled = cases[cases.recalled]
    recalled = recalled.sample(min(len(recalled), round(size * recalled_share)), random_state=0)
    others = cases[~cases.recalled].sample(size - len(recalled), random_state=0)
    return pd.concat([recalled, others]).sample(frac=1, random_state=0).reset_index(drop=True)


def as_warning(row) -> Warning:
    return Warning(
        make=row.make, model=row.model, model_year=row.model_year, part=row.part, before=row.before
    )


def with_answers(spark, catalog: str, drafts: pd.DataFrame) -> pd.DataFrame:
    """Adds the recall notices. Drafts without a later recall drop out."""
    spark.createDataFrame(drafts).createOrReplaceTempView("drafts")
    return spark.sql(ANSWERS.format(catalog=catalog)).toPandas()
