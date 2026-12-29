"""Runs in Databricks: lets each way investigate the same past warnings and compares them."""

import argparse
import asyncio
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import mlflow
import pandas as pd
from databricks.sdk import WorkspaceClient
from databricks.sdk.runtime import spark
from langchain.mcp import MCPAdapter
from langchain_core.callbacks import UsageMetadataCallbackHandler

import investigate
from evaluation.cases import as_warning, load_cases
from evaluation.judge import named_the_failure
from evaluation.scores import difference, summary
from evaluation.ways import WAYS
from investigate.checks import problems
from investigate.evidence import Evidence
from investigate.graph import Context
from investigate.model import chat_model

# The evidence server is a service of its own. For the test it runs inside this program.
sys.path.append(str(Path(investigate.__file__).parents[2] / "evidence"))
from evidence.embed import question_embedder  # noqa: E402
from evidence.server import build_server  # noqa: E402
from evidence.store import DatabricksStore  # noqa: E402


class Usage(UsageMetadataCallbackHandler):
    """Counts the calls and the tokens of one investigation."""

    calls = 0

    def on_llm_end(self, response, **kwargs):
        self.calls += 1
        super().on_llm_end(response, **kwargs)

    @property
    def tokens(self) -> int:
        return sum(used["total_tokens"] for used in self.usage_metadata.values())


async def investigate_one(graph, tools, model, row) -> dict:
    evidence, usage, begin = Evidence(tools, as_warning(row)), Usage(), time.monotonic()
    first, case, error, steps = None, None, None, []
    try:
        async for step in graph.astream(
            {}, context=Context(evidence, model), config={"callbacks": [usage]}
        ):
            for name, change in step.items():
                case = (change or {}).get("case", case)
                steps.append(f"{name} until {time.monotonic() - begin:.0f} s")
                if name == "write" and first is None:
                    first = problems(case, evidence)
    except Exception as problem:
        error = f"{type(problem).__name__}: {problem}"[:300]
    result = {"error": error, "calls": usage.calls, "tokens": usage.tokens, "steps": steps}
    result["seconds"] = time.monotonic() - begin
    if not error:
        result |= {"first_problems": len(first), "problems": first, "quotes": len(case.evidence)}
        result |= case.model_dump()
    return result


async def investigate_all(graph, tools, model, cases, at_once: int) -> pd.DataFrame:
    gate = asyncio.Semaphore(at_once)

    async def one(row):
        async with gate:
            return await investigate_one(graph, tools, model, row)

    results = await asyncio.gather(*(one(row) for row in cases.itertuples()))
    return pd.concat([cases, pd.DataFrame(results, index=cases.index)], axis=1)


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
    parser.add_argument("--model", required=True)
    parser.add_argument("--effort", default="low")
    parser.add_argument("--at-once", type=int, default=6)
    return parser


def prepare(options):
    """The real data, the past warnings and the language model."""
    # A trace shows every step of an investigation. One in ten is enough to look at.
    os.environ["MLFLOW_TRACE_SAMPLING_RATIO"] = "0.1"
    mlflow.set_experiment(options.experiment)
    mlflow.langchain.autolog()
    folder = f"/Volumes/{options.catalog}/ml/open_models/snowflake--snowflake-arctic-embed-s"
    store = DatabricksStore(
        WorkspaceClient(), options.warehouse, question_embedder(folder), options.catalog
    )
    cases = load_cases(spark, options.catalog, options.part, options.cases)
    print(f"{len(cases)} warnings, a recall followed {cases.recalled.sum()}", flush=True)
    return store, cases, chat_model(options.model, reasoning_effort=options.effort)


async def main():
    parser = options_for_all()
    parser.add_argument("--ways", nargs="+", default=list(WAYS))
    parser.add_argument("--judge", required=True)
    options = parser.parse_args()
    store, cases, model = prepare(options)
    judge = chat_model(options.judge)

    results = {}
    async with MCPAdapter(build_server(store)) as adapter:
        tools = await adapter.list_tools()
        with mlflow.start_run(run_name=f"{options.part}: {options.model}"):
            mlflow.log_params(vars(options))
            for way in options.ways:
                with mlflow.start_run(run_name=way, nested=True):
                    begin = time.monotonic()
                    results[way] = await investigate_all(
                        WAYS[way], tools, model, cases, options.at_once
                    )
                    same, luck = await named_the_failure(judge, results[way])
                    results[way] = results[way].assign(named=same)
                    scores = summary(results[way]) | {"named_by_luck": luck}
                    scores |= {"named_the_failure": float(same.mean())}
                    mlflow.log_metrics(scores)
                    save(results[way], way, options)
                minutes = (time.monotonic() - begin) / 60
                print(way, {k: round(v, 3) for k, v in scores.items()}, f"{minutes:.1f} min")
                print(results[way].error.dropna().value_counts().head(3).to_string(), flush=True)
            for i, new in enumerate(options.ways):
                for old in options.ways[:i]:
                    low, high = difference(results[new], results[old])
                    name = f"{new} minus {old}".replace(" ", "_")
                    mlflow.log_metrics({f"{name}_low": low, f"{name}_high": high})


def run(work):
    """A job already runs an event loop in its main thread, so the work gets one of its own."""
    ThreadPoolExecutor(1).submit(lambda: asyncio.run(work())).result()


if __name__ == "__main__":
    run(main)
