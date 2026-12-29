import logging
import os

import psycopg
from fastapi import FastAPI, HTTPException

from app.investigations import router

log = logging.getLogger(__name__)
app = FastAPI(title="Recall Radar agent API")
app.include_router(router)

# Without limits, a database that never answers would leave the check hanging.
CONNECT_SECONDS = 2
QUERY_MILLISECONDS = 1000


@app.get("/health/live")
def live() -> dict[str, str]:
    """The process is running. This must not check other services."""
    return {"status": "UP"}


@app.get("/health/ready")
def ready() -> dict[str, str]:
    """The service can do its job, so its database must answer."""
    try:
        with psycopg.connect(
            os.environ["DATABASE_URL"],
            connect_timeout=CONNECT_SECONDS,
            options=f"-c statement_timeout={QUERY_MILLISECONDS}",
        ) as connection:
            connection.execute("SELECT 1")
    except (KeyError, psycopg.Error) as error:
        # The reason goes to the log. Callers only learn that the service is not ready.
        log.warning("Not ready: %s", type(error).__name__)
        raise HTTPException(503, "Database not reachable") from error
    return {"status": "UP"}
