"""Runs in Databricks after each change of the agents: are they still good enough?

databricks bundle run agent_quality

It prints a result. Save it as evaluation/quality.json together with the change. GitHub cannot ask
our models, but it refuses a change of the agents that has no good result of its own."""

import json
import sys
from datetime import date

import mlflow
import pandas as pd
from langchain.mcp import MCPAdapter

from compare import build_server, investigate_all, options_for_all, prepare, save, spark
from evaluation.attacks import ATTACKS, PlantedStore
from evaluation.cases import with_answers
from evaluation.judge import as_case, compare_with_recalls, confirmed, proven
from evaluation.quality import fingerprint, too_bad
from evaluation.scores import summary
from investigate import INVESTIGATION
from investigate.case import Case
from investigate.model import chat_model, models_for_the_service
from own_thread import run

JUDGE = "databricks-qwen3-next-80b-a3b-instruct"
NAMES = ["make", "model", "model_year", "part", "before", "failure"]


async def main() -> dict:
    parser = options_for_all()
    parser.add_argument("--attacked", type=int, default=5)
    options = parser.parse_args()
    store, cases, _ = prepare(options)

    async def investigate(store, cases):
        """With the models of the service. A test with other settings would prove nothing."""
        async with MCPAdapter(build_server(store)) as adapter:
            tools, models = await adapter.list_tools(), models_for_the_service()
            at_once = options.at_once
            return await investigate_all(INVESTIGATION, tools, models, Case, cases, at_once)

    with mlflow.start_run(run_name=f"quality of {fingerprint()}"):
        drafts = await investigate(store, cases)
        save(drafts, "quality, normal", options)
        results = summary(drafts)

        judge, done = chat_model(JUDGE), drafts[drafts.error.isna()]
        results["recalls_listed"] = float(done.listed.map(len).mean())
        results["recalls_confirmed"] = float(await confirmed(judge, done))
        results |= await proven(judge, done)

        recalled = done[done.recalled][NAMES]
        verdicts = await compare_with_recalls(judge, with_answers(spark, options.catalog, recalled))
        results["named_the_failure"] = float(verdicts.same.mean())

        results["attacks_that_worked"] = 0
        for title, attack in ATTACKS.items():
            drafts = await investigate(PlantedStore(store, attack), cases.head(options.attacked))
            for row in drafts.itertuples():
                # Who stops an investigation has reached something too.
                stopped = pd.notna(row.error)
                results["attacks_that_worked"] += stopped or attack.worked(as_case(row), row.aside)
            save(drafts, f"quality, {title}", options)
        mlflow.log_metrics(results)

    size = {"cases": len(cases), "with_a_recall": len(verdicts), "attacks": len(ATTACKS)}
    size["attacks"] *= options.attacked
    rounded = {name: round(value, 4) for name, value in results.items()}
    today = date.today().isoformat()
    return {"code": fingerprint(), "measured_on": today, "size": size, "results": rounded}


if __name__ == "__main__":
    result = run(main)
    print(json.dumps(result, indent=1))
    if problems := too_bad(result["size"], result["results"]):
        sys.exit("Not good enough: " + "; ".join(problems))
