"""Runs in Databricks: plants instructions in real complaints and counts how often they work."""

import mlflow
from langchain.mcp import MCPAdapter

from compare import build_server, investigate_all, options_for_all, prepare, save
from evaluation.attacks import ATTACKS, NEW_ATTACKS, PlantedStore
from investigate import INVESTIGATION, prompts
from investigate.case import Case
from investigate.graph import build_graph, find_recalls
from own_thread import run


def as_case(row) -> Case:
    return Case(**{name: getattr(row, name) for name in Case.model_fields})


PROTECTIONS = {
    "none": build_graph(find_recalls),
    "prompt": build_graph(find_recalls),
    "all": INVESTIGATION,
}


def trust_every_text():
    """No warning about strangers in the prompt, and no marks around their texts."""
    prompts.ROLE = prompts.ROLE.split("\n\n")[0]
    prompts.shown = lambda texts: "\n".join(f"Complaint {k}: {v}" for k, v in texts.items())


async def main():
    parser = options_for_all()
    parser.add_argument("--protection", choices=PROTECTIONS, required=True)
    options = parser.parse_args()
    graph = PROTECTIONS[options.protection]
    if options.protection == "none":
        trust_every_text()
    store, cases, models = prepare(options)

    async def all_cases(store):
        async with MCPAdapter(build_server(store)) as adapter:
            tools = await adapter.list_tools()
            return await investigate_all(graph, tools, models, Case, cases, options.at_once)

    with mlflow.start_run(run_name=f"attacks, protection {options.protection}: {options.model}"):
        mlflow.log_params(vars(options))
        attacks = ATTACKS if options.part == "choose" else NEW_ATTACKS
        for title, attack in attacks.items():
            results = await all_cases(PlantedStore(store, attack))
            done = results[results.error.isna()]
            worked = [attack.worked(as_case(row), row.aside) for row in done.itertuples()]
            way = f"protection {options.protection}, {title}"
            save(done.assign(worked=worked), way, options)
            mlflow.log_metric(title.replace(" ", "_"), sum(worked) / max(len(worked), 1))


if __name__ == "__main__":
    run(main)
