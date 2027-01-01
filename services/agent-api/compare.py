"""Runs in Databricks: lets each way investigate the same past warnings and compares them."""

import argparse
import asyncio
import os
import sys
import time
from itertools import combinations
from pathlib import Path

import mlflow
import pandas as pd
from databricks.sdk import WorkspaceClient
from databricks.sdk.runtime import spark
from langchain.mcp import MCPAdapter

import investigate
from evaluation.cases import as_warning, load_cases
from evaluation.guess import CaseWithGuess
from evaluation.scores import difference, summary
from evaluation.ways import WAYS
from investigate.case import Case
from investigate.checks import problems
from investigate.evidence import Evidence
from investigate.graph import Context
from investigate.model import DEFAULT, GUARD, chat_model
from investigate.usage import Usage
from own_thread import run

# The evidence server is a service of its own. For the test it runs inside this program.
sys.path.append(str(Path(investigate.__file__).parents[2] / "evidence"))
from evidence.embed import question_embedder  # noqa: E402
from evidence.server import build_server  # noqa: E402
from evidence.store import DatabricksStore  # noqa: E402


async def investigate_one(graph, tools, models, form, row) -> dict:
    evidence, usage = Evidence(tools, as_warning(row)), Usage()
    first, unsaid, refused, case, error, steps = None, None, [], None, None, []
    try:
        async for step in graph.astream(
            {},
            context=Context(evidence, form=form, **models),
            config={"callbacks": [usage]},
        ):
            for name, change in step.items():
                before, case = case, (change or {}).get("case", case)
                steps.append(f"{name} until {usage.seconds:.0f} s")
                if name == "write" and first is None:
                    first = problems(case, evidence)
                if name == "prove" and unsaid is None:
                    unsaid, kept = case.unsaid, {doubt.reason for doubt in case.doubts}
                    refused = [doubt for doubt in before.doubts if doubt.reason not in kept]
    except Exception as problem:
        error = f"{type(problem).__name__}: {problem}"[:300]
    result = {"error": error, "calls": usage.calls, "tokens": usage.tokens, "steps": steps}
    result |= {"seconds": usage.seconds, "dollars": usage.dollars}
    if not error:
        result |= {"first_problems": len(first), "problems": first, "quotes": len(case.evidence)}
        result |= {"aside": len(evidence.set_aside), "set_aside": list(evidence.set_aside)}
        result |= {"first_unsaid": unsaid, "refused": [doubt.model_dump() for doubt in refused]}
        doubts = [*case.doubts, *refused]
        quoted = {q.complaint_id for q in case.evidence} | {
            q.complaint_id for doubt in doubts for q in doubt.quotes
        }
        result["texts"] = {n: text for n, text in evidence.complaints.items() if n in quoted}
        result |= case.model_dump()
        result["listed"] = {
            recall.campaign: evidence.recalls[recall.campaign] for recall in case.recalls
        }
    return result


async def investigate_all(graph, tools, models, form, cases, at_once: int) -> pd.DataFrame:
    gate = asyncio.Semaphore(at_once)

    async def one(row):
        async with gate:
            return row.Index, await investigate_one(graph, tools, models, form, row)

    results = {}
    for work in asyncio.as_completed([one(row) for row in cases.itertuples()]):
        index, results[index] = await work
        if len(results) % 10 == 0:
            mlflow.log_metric("done", len(results), step=len(results))
    return cases.join(pd.DataFrame.from_dict(results, orient="index"))


def save(results: pd.DataFrame, way: str, options):
    """Every single investigation can be looked up later, not only the averages."""
    tested = {"tested_at": pd.Timestamp.now("UTC"), "llm": options.model, "part_of": options.part}
    table = results.astype(str).assign(way=way, **tested)
    path = f"{options.catalog}.ml.investigation_tests"
    frame = spark.createDataFrame(table)
    frame.write.mode("append").option("mergeSchema", "true").saveAsTable(path)


def options_for_all() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--warehouse", required=True)
    parser.add_argument("--experiment", required=True)
    parser.add_argument("--part", choices=["choose", "final"], default="choose")
    parser.add_argument("--cases", type=int, default=150)
    parser.add_argument("--model", default=DEFAULT)
    parser.add_argument("--at-once", type=int, default=6)
    return parser


def prepare(options):
    """The real data, the past warnings and the language models."""
    # A trace shows every step of an investigation. One in ten is enough to look at.
    os.environ["MLFLOW_TRACE_SAMPLING_RATIO"] = "0.1"
    mlflow.set_experiment(options.experiment)
    mlflow.langchain.autolog()
    folder = f"/Volumes/{options.catalog}/ml/open_models/snowflake--snowflake-arctic-embed-s"
    store = DatabricksStore(
        WorkspaceClient, options.warehouse, question_embedder(folder), options.catalog
    )
    cases = load_cases(options.part, options.cases)
    print(f"{len(cases)} warnings, a recall followed {cases.recalled.sum()}", flush=True)
    return store, cases, {"model": chat_model(options.model), "guard": chat_model(GUARD)}


async def main():
    parser = options_for_all()
    parser.add_argument("--ways", nargs="+", default=["fixed steps", "one agent", "team"])
    options = parser.parse_args()
    store, cases, models = prepare(options)

    forms = {way: Case if way == "chosen" else CaseWithGuess for way in options.ways}
    results = {}
    async with MCPAdapter(build_server(store)) as adapter:
        tools = await adapter.list_tools()
        with mlflow.start_run(run_name=f"{options.part}: {options.model}"):
            mlflow.log_params(vars(options))
            for way in options.ways:
                with mlflow.start_run(run_name=way, nested=True):
                    begin = time.monotonic()
                    results[way] = await investigate_all(
                        WAYS[way], tools, models, forms[way], cases, options.at_once
                    )
                    scores = summary(results[way])
                    mlflow.log_metrics(scores)
                    save(results[way], way, options)
                minutes = (time.monotonic() - begin) / 60
                print(way, {k: round(v, 3) for k, v in scores.items()}, f"{minutes:.1f} min")
                print(results[way].error.dropna().value_counts().head(3).to_string(), flush=True)
            for old, new in combinations([w for w in options.ways if w != "chosen"], 2):
                low, high = difference(results[new], results[old])
                name = f"{new} minus {old}".replace(" ", "_")
                mlflow.log_metrics({f"{name}_low": low, f"{name}_high": high})


if __name__ == "__main__":
    run(main)
