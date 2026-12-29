"""Runs in Databricks: replays past years and prints how each way of ranking would have done."""

import argparse

from databricks.sdk.runtime import spark

from detection.compare import compare
from detection.history import build_history


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--years", type=int, nargs="+", required=True)
    parser.add_argument("--per-month", type=int, default=20)
    options = parser.parse_args()
    monthly = spark.read.table(f"{options.catalog}.gold.monthly_complaints").toPandas()
    recalls = spark.read.table(f"{options.catalog}.gold.first_recalls").toPandas()
    history = build_history(monthly, recalls)
    print(len(history.cells), "vehicle parts,", history.months[0], "to", history.months[-1])
    results = compare(history, options.years, options.per_month)
    print(results.round(3).to_string(index=False))
    numbers = ["precision", "caught", "median_lead_months"]
    print(results.groupby("way")[numbers].mean().sort_values("precision").round(3).to_string())


if __name__ == "__main__":
    main()
