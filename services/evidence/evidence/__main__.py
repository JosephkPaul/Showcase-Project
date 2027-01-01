"""Offers the same tools to an assistant on this computer, such as Claude Code: python -m evidence

It uses the sign-in of this computer, and no other computer can reach it."""

import os
from functools import cache

from databricks.sdk import WorkspaceClient

from evidence.embed import question_embedder
from evidence.server import build_server
from evidence.store import DatabricksStore


@cache
def small_model():
    """Loaded with the first search. An assistant gives up when a server starts too slowly."""
    return question_embedder(os.environ.get("EMBEDDING_MODEL_FOLDER"))


store = DatabricksStore(
    WorkspaceClient,
    os.environ["DATABRICKS_WAREHOUSE_ID"],
    lambda failure: small_model()(failure),
    catalog=os.environ.get("DATABRICKS_CATALOG", "workspace"),
)
build_server(store).run("stdio")
