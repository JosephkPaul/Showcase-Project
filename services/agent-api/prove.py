"""Runs in Databricks: which model finds claims that no driver makes, and doubts that are guesses"""

import argparse
import asyncio

import mlflow

from evaluation.claims import examples, judged, summary
from investigate.case import Case
from investigate.model import chat_model
from investigate.proving import Proof, prove
from own_thread import run


async def measure(name: str, tests: list[dict]) -> tuple[dict, list[dict]]:
    """The numbers of one model, and its mistakes to look at."""
    ask = chat_model(name).with_structured_output(Proof).ainvoke
    cases = [prove(ask, test["case"], test["evidence"]) for test in tests]
    answers = await asyncio.gather(*cases, return_exceptions=True)
    good = [pair for pair in zip(tests, answers, strict=True) if isinstance(pair[1], Case)]
    results = [judged(test, answer) for test, answer in good]
    mistakes = [
        {"sentence": test["failure"], "marked": answer.unsaid}
        for (test, answer), one in zip(good, results, strict=True)
        if one["found"] is False or one["wrong"]
    ]
    return {"answered": len(good) / len(tests)} | summary(results), mistakes


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--experiment", required=True)
    parser.add_argument("--models", nargs="+", required=True)
    options = parser.parse_args()
    mlflow.set_experiment(options.experiment)
    tests = examples()
    # Each model has its own limit of calls, so they can work at the same time.
    results = await asyncio.gather(*[measure(name, tests) for name in options.models])
    for name, (numbers, mistakes) in zip(options.models, results, strict=True):
        with mlflow.start_run(run_name=f"proof by {name}"):
            mlflow.log_metrics(numbers)
        print(name, {key: round(value, 2) for key, value in numbers.items()})
        print(*[f"   {mistake}" for mistake in mistakes], sep="\n", flush=True)


if __name__ == "__main__":
    run(main)
