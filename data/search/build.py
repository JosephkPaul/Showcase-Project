"""Runs in Databricks: writes the recall texts and brings the search index up to date."""

import argparse
import time

from databricks.ai_search.client import AISearchClient
from databricks.sdk.runtime import spark

from search.documents import CREATE, MERGE

COLUMNS = ["campaign", "text", "parts", "vehicles", "reported_date"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--endpoint", required=True)
    parser.add_argument("--models", nargs="+", required=True)
    options = parser.parse_args()
    for statement in (CREATE, MERGE):
        spark.sql(statement.format(catalog=options.catalog)).show()

    client = AISearchClient(disable_notice=True)
    if not client.endpoint_exists(options.endpoint):
        client.create_endpoint(options.endpoint, "STANDARD")
    client.wait_for_endpoint(options.endpoint, verbose=True)

    for model in options.models:
        name = index_name(options.catalog, model)
        begin = time.time()
        if client.index_exists(options.endpoint, name):
            index = client.get_index(options.endpoint, name)
            index.sync()
        else:
            index = client.create_delta_sync_index(
                endpoint_name=options.endpoint,
                index_name=name,
                source_table_name=f"{options.catalog}.gold.recall_documents",
                pipeline_type="TRIGGERED",
                primary_key="campaign",
                embedding_source_column="text",
                embedding_model_endpoint_name=model,
                columns_to_sync=COLUMNS,
            )
        index.wait_until_ready(verbose=True)
        print(name, f"ready after {time.time() - begin:.0f} seconds", index.describe()["status"])


def index_name(catalog: str, model: str) -> str:
    return f"{catalog}.gold.recalls_by_{model.removeprefix('databricks-').replace('-', '_')}"


if __name__ == "__main__":
    main()
