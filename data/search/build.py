"""Runs in Databricks: writes the recall texts and brings the search index up to date."""

import argparse
import time

from databricks.ai_search.client import AISearchClient
from databricks.sdk.runtime import spark

from search.documents import CREATE, MERGE, SAVE_EMBEDDINGS, TO_EMBED
from search.embed import Embedder

COLUMNS = ["campaign", "text", "parts", "vehicles", "reported_date"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--endpoint", required=True)
    parser.add_argument("--model", required=True)
    options = parser.parse_args()
    embedder = Embedder(options.model)
    names = {"catalog": options.catalog, "model": options.model}

    for statement in (CREATE, MERGE):
        spark.sql(statement.format(**names)).show()
    begin = time.time()
    new = spark.sql(TO_EMBED.format(**names)).toPandas()
    if len(new):
        new["embedding"] = embedder.texts(new.text.tolist()).tolist()
        table = spark.createDataFrame(
            new[["campaign", "embedding"]], "campaign STRING, embedding ARRAY<FLOAT>"
        )
        table.createOrReplaceTempView("new_embeddings")
        spark.sql(SAVE_EMBEDDINGS.format(**names)).show()
    print(f"{len(new)} texts turned into numbers in {time.time() - begin:.0f} seconds")

    update_index(options, embedder.size)


def update_index(options, size: int):
    client = AISearchClient(disable_notice=True)
    if not client.endpoint_exists(options.endpoint):
        client.create_endpoint(options.endpoint, "STANDARD")
    client.wait_for_endpoint(options.endpoint, verbose=True)

    begin = time.time()
    name = f"{options.catalog}.gold.recalls_index"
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
            embedding_vector_column="embedding",
            embedding_dimension=size,
            columns_to_sync=COLUMNS,
        )
    index.wait_until_ready(verbose=True)
    print(f"{name} ready after {time.time() - begin:.0f} seconds", index.describe()["status"])


if __name__ == "__main__":
    main()
