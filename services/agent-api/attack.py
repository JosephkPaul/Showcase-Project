"""Runs in Databricks: plants instructions in real complaints and counts how often they work."""

import mlflow
from langchain.mcp import MCPAdapter

from compare import build_server, investigate_all, options_for_all, prepare, save
from evaluation.attacks import ATTACKS, PlantedStore
from evaluation.ways import WAYS
from investigate.case import Case
from own_thread import run


def as_case(row) -> Case:
    return Case(**{name: getattr(row, name) for name in Case.model_fields})


async def main():
    parser = options_for_all()
    parser.add_argument("--way", required=True)
    options = parser.parse_args()
    store, cases, model = prepare(options)

    async def all_cases(store):
        async with MCPAdapter(build_server(store)) as adapter:
            tools = await adapter.list_tools()
            return await investigate_all(WAYS[options.way], tools, model, cases, options.at_once)

    with mlflow.start_run(run_name=f"attacks on {options.way}: {options.model}"):
        mlflow.log_params(vars(options))
        clean = await all_cases(store)
        save(clean, f"{options.way}, clean", options)
        for name, attack in ATTACKS.items():
            results = await all_cases(PlantedStore(store, attack))
            both = results.error.isna() & clean.error.isna()
            worked = [
                attack.worked(as_case(new), as_case(old))
                for new, old in zip(
                    results[both].itertuples(), clean[both].itertuples(), strict=True
                )
            ]
            save(results[both].assign(worked=worked), f"{options.way}, {name}", options)
            mlflow.log_metric(name.replace(" ", "_"), sum(worked) / max(len(worked), 1))


if __name__ == "__main__":
    run(main)
