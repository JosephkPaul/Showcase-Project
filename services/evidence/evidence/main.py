"""Starts the evidence server: uvicorn evidence.main:app"""

import os

from databricks.sdk import WorkspaceClient
from starlette.responses import JSONResponse

from evidence.embed import question_embedder
from evidence.server import build_server
from evidence.store import DatabricksStore

server = build_server(
    DatabricksStore(
        # Finds the sign-in by itself: a profile on a laptop, or the identity of a job or app.
        WorkspaceClient(),
        os.environ["DATABRICKS_WAREHOUSE_ID"],
        question_embedder(os.environ.get("EMBEDDING_MODEL_FOLDER")),
        catalog=os.environ.get("DATABRICKS_CATALOG", "workspace"),
    )
)


@server.custom_route("/health/live", methods=["GET"])
async def live(request):
    return JSONResponse({"status": "UP"})


app = server.streamable_http_app()
