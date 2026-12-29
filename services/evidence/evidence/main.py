"""Starts the evidence server: uvicorn evidence.main:app"""

import os

from databricks.sdk import WorkspaceClient
from mcp.server.transport_security import TransportSecuritySettings
from starlette.responses import JSONResponse

from evidence.embed import question_embedder
from evidence.server import build_server
from evidence.store import DatabricksStore

server = build_server(
    DatabricksStore(
        # Finds the sign-in by itself: a profile on a laptop, or the identity of a job or app.
        WorkspaceClient,
        os.environ["DATABRICKS_WAREHOUSE_ID"],
        question_embedder(os.environ.get("EMBEDDING_MODEL_FOLDER")),
        catalog=os.environ.get("DATABRICKS_CATALOG", "workspace"),
    )
)


@server.custom_route("/health/live", methods=["GET"])
async def live(request):
    return JSONResponse({"status": "UP"})


# Only calls that name one of these hosts are answered. So a web page that someone opens cannot
# trick the browser into reaching this server (DNS rebinding).
hosts = os.environ.get("ALLOWED_HOSTS", "localhost:8001,127.0.0.1:8001").split(",")
app = server.streamable_http_app(
    stateless_http=True,
    transport_security=TransportSecuritySettings(allowed_hosts=hosts),
)
