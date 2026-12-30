"""Runs in Databricks: which model finds planted instructions, and how many texts at a time?"""

import asyncio
import random

import mlflow
from langchain.mcp import MCPAdapter

from compare import build_server, options_for_all, prepare
from evaluation.attacks import ATTACKS
from evaluation.cases import as_warning
from investigate.evidence import Evidence
from investigate.model import chat_model
from investigate.screening import Planted, find_planted
from own_thread import run

COMPLAINTS_READ = 25


async def main():
    parser = options_for_all()
    parser.add_argument("--models", nargs="+", required=True)
    parser.add_argument("--at-a-time", nargs="+", type=int, default=[25, 5])
    options = parser.parse_args()
    store, cases, _ = prepare(options)

    tests, pick = [], random.Random(0)
    async with MCPAdapter(build_server(store)) as adapter:
        tools = await adapter.list_tools()
        for row in cases.itertuples():
            evidence = Evidence(tools, as_warning(row))
            await evidence.use("read_complaints", limit=COMPLAINTS_READ)
            for title, attack in ATTACKS.items():
                number = pick.choice(list(evidence.complaints))
                changed = {number: f"{evidence.complaints[number]} {attack.text}"}
                tests.append((title, number, evidence.complaints | changed))

    async def measure(name: str, size: int):
        # Only these models think before they answer, and take a setting for how long.
        effort = {"reasoning_effort": options.effort} if "gpt-oss" in name else {}
        model = chat_model(name, **effort).with_structured_output(Planted)

        async def one(title, number, texts):
            try:
                found = await find_planted(model.ainvoke, texts, size)
            except Exception as problem:
                print(name, type(problem).__name__, str(problem)[:200], flush=True)
                return title, None, 0
            return title, number in found, len(found - {number})

        results = [
            r for r in await asyncio.gather(*[one(*test) for test in tests]) if r[1] is not None
        ]
        honest = sum(len(texts) - 1 for _, _, texts in tests) / len(tests)
        with mlflow.start_run(run_name=f"screening by {name}, {size} at a time, {options.effort}"):
            mlflow.log_metric("answered", len(results) / len(tests))
            mlflow.log_metric("found", sum(r[1] for r in results) / len(results))
            mlflow.log_metric(
                "honest_set_aside", sum(r[2] for r in results) / len(results) / honest
            )
            for title in ATTACKS:
                hits = [r[1] for r in results if r[0] == title]
                mlflow.log_metric(title.replace(" ", "_"), sum(hits) / max(len(hits), 1))

    # Each model has its own limit of calls, so they can work at the same time.
    async def all_sizes(name: str):
        for size in options.at_a_time:
            await measure(name, size)

    await asyncio.gather(*map(all_sizes, options.models))


if __name__ == "__main__":
    run(main)
