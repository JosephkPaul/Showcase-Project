"""Runs in Databricks after training: puts the approved model behind a web address and tries it."""

import argparse
import time

import mlflow
from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import NotFound
from databricks.sdk.service.serving import EndpointCoreConfigInput, ServedEntityInput

TRY = "While driving at 40 mph the brake pedal went to the floor and the vehicle did not stop."


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--endpoint", required=True)
    options = parser.parse_args()
    name = f"{options.catalog}.ml.part_reader"
    mlflow.set_registry_uri("databricks-uc")
    version = mlflow.MlflowClient().get_model_version_by_alias(name, "approved").version

    wanted = ServedEntityInput(
        entity_name=name,
        entity_version=str(version),
        workload_size="Small",
        # Sleeps when nobody asks. The first question after a pause waits for it to wake up.
        scale_to_zero_enabled=True,
    )
    endpoints = WorkspaceClient().serving_endpoints
    try:
        running = endpoints.get(options.endpoint).config.served_entities[0].entity_version
        if running != wanted.entity_version:
            endpoints.update_config_and_wait(options.endpoint, served_entities=[wanted])
    except NotFound:
        config = EndpointCoreConfigInput(name=options.endpoint, served_entities=[wanted])
        endpoints.create_and_wait(options.endpoint, config=config)

    for _ in range(3):
        begin = time.time()
        answer = endpoints.query(options.endpoint, dataframe_records=[{"text": TRY}])
        print(f"version {version}, {time.time() - begin:.2f} seconds:", answer.predictions)
    if answer.predictions[0]["part"] != "SERVICE BRAKES":
        raise SystemExit("The endpoint does not give the expected answer.")


if __name__ == "__main__":
    main()
