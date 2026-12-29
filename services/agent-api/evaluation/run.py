"""Runs in Databricks: lets each way investigate the same past warnings and compares them."""

import argparse
import asyncio
import os
import sys
import time
from pathlib import Path

# A job runs this file directly, so both services have to be on the path.
SERVICES = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(SERVICES / "agent-api"), str(SERVICES / "evidence")]

import mlflow  # noqa: E402
import pandas as pd  # noqa: E402
from databricks.sdk import WorkspaceClient  # noqa: E402
from databricks.sdk.runtime import spark  # noqa: E402
from evidence.embed import question_embedder  # noqa: E402
from evidence.server import build_server  # noqa: E402
from evidence.store import DatabricksStore  # noqa: E402
from langchain.mcp import MCPAdapter  # noqa: E402
from langchain_core.callbacks import UsageMetadataCallbackHandler  # noqa: E402

from evaluation.cases import as_warning, load_cases  # noqa: E402
from evaluation.scores import difference, summary  # noqa: E402
from evaluation.ways import WAYS  # noqa: E402
from investigate.checks import problems  # noqa: E402
from investigate.evidence import Evidence  # noqa: E402
from investigate.graph import Context  # noqa: E402
from investigate.model import chat_model  # noqa: E402


class Usage(UsageMetadataCallbackHandler):
    """Counts the calls and the tokens of one investigation."""

    calls = 0

    def on_llm_end(self, response, **kwargs):
        self.calls += 1
        super().on_llm_end(response, **kwargs)

    @property
    def tokens(self) -> int:
        return sum(used["total_tokens"] for used in self.usage_metadata.values())


async def investigate(graph, tools, model, row) -> dict:
    evidence, usage, begin = Evidence(tools, as_warning(row)), Usage(), time.monotonic()
    first, case, error = None, None, None
    try:
        async for step in graph.astream(
            {}, context=Context(evidence, model), config={"callbacks": [usage]}
        ):
            for name, change in step.items():
                case = (change or {}).get("case", case)
                if name == "write" and first is None:
                    first = problems(case, evidence)
    except Exception as problem:
        error = f"{type(problem).__name__}: {problem}"[:300]
    result = {"error": error, "calls": usage.calls, "tokens": usage.tokens}
    result["seconds"] = time.monotonic() - begin
    if not error:
        result |= {"first_problems": len(first), "problems": first, "quotes": len(case.evidence)}
        result |= case.model_dump()
    return result


async def investigate_all(graph, tools, model, cases, at_once: int) -> pd.DataFrame:
    gate = asyncio.Semaphore(at_once)

    async def one(row):
        async with gate:
            return await investigate(graph, tools, model, row)

    results = await asyncio.gather(*(one(row) for row in cases.itertuples()))
    return pd.concat([cases, pd.DataFrame(results, index=cases.index)], axis=1)


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--warehouse", required=True)
    parser.add_argument("--experiment", required=True)
    parser.add_argument("--part", choices=["choose", "final"], default="choose")
    parser.add_argument("--cases", type=int, default=150)
    parser.add_argument("--ways", nargs="+", default=list(WAYS))
    parser.add_argument("--model", required=True)
    parser.add_argument("--effort", default="low")
    parser.add_argument("--at-once", type=int, default=6)
    options = parser.parse_args()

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
    model = chat_model(options.model, reasoning_effort=options.effort)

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
                    scores = summary(results[way])
                    mlflow.log_metrics(scores)
                    mlflow.log_table(results[way].astype(str), "investigations.json")
                minutes = (time.monotonic() - begin) / 60
                print(way, {k: round(v, 3) for k, v in scores.items()}, f"{minutes:.1f} min")
                print(results[way].error.dropna().value_counts().head(3).to_string(), flush=True)
            for i, new in enumerate(options.ways):
                for old in options.ways[:i]:
                    low, high = difference(results[new], results[old])
                    print(f"{new} minus {old}: {low:+.3f} to {high:+.3f}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
