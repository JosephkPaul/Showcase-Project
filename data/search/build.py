"""Runs in Databricks: writes the recall texts and brings the search index up to date."""

import argparse
import time

from databricks.ai_search.client import AISearchClient
from databricks.sdk.runtime import spark

from search.documents import CREATE, MERGE, SAVE_EMBEDDINGS, TO_EMBED
from search.embed import Embedder

COLUMNS = ["campaign", "text", "parts", "vehicles", "reported_date"]
# Small steps, so that a stopped job goes on where it was.
SAVE_EVERY = 1000


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--endpoint", required=True)
    parser.add_argument("--model", required=True)
    options = parser.parse_args()
    names = {"catalog": options.catalog, "model": options.model}

    for statement in (CREATE, MERGE):
        spark.sql(statement.format(**names)).show()
    embedder = Embedder(options.model, f"/Volumes/{options.catalog}/ml/open_models")
    embed_new_texts(embedder, names)
    update_index(options, embedder.size)


def embed_new_texts(embedder: Embedder, names: dict[str, str]):
    todo = spark.sql(TO_EMBED.format(**names)).toPandas()
    begin = time.time()
    for start in range(0, len(todo), SAVE_EVERY):
        part = todo.iloc[start : start + SAVE_EVERY]
        found = part[["campaign"]].assign(embedding=embedder.texts(part.text.tolist()).tolist())
        frame = spark.createDataFrame(found, "campaign STRING, embedding ARRAY<FLOAT>")
        frame.createOrReplaceTempView("new_embeddings")
        spark.sql(SAVE_EMBEDDINGS.format(**names))
        print(f"{start + len(part)} of {len(todo)}, {time.time() - begin:.0f} s", flush=True)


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
        # The status is up to 10 seconds old, so right after the call it still shows no update.
        time.sleep(15)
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
    index.wait_until_ready(verbose=True, wait_for_updates=True)
    print(f"{name} ready after {time.time() - begin:.0f} seconds", index.describe()["status"])


if __name__ == "__main__":
    main()
