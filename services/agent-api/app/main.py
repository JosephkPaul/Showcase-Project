import httpx2
from fastapi import FastAPI, HTTPException

from app.cases import CaseService
from app.investigations import router

app = FastAPI(title="Recall Radar agent API")
app.include_router(router)


@app.get("/health")
def health() -> dict[str, str]:
    """The process is running. This must not check other services: a problem there would take this
    service away too, although only it can tell the person what is wrong."""
    return {"status": "UP"}


@app.get("/health/start")
async def can_start() -> dict[str, str]:
    """Kubernetes asks this until the first good answer. Only then, a new copy gets work and an old
    one stops. So a version with a wrong address or password never meets a person."""
    try:
        async with CaseService() as cases:
            await cases.read(0)  # There is no case 0, but only the case service can tell.
    except httpx2.HTTPError as problem:
        raise HTTPException(503, "The case service does not answer, or not to me") from problem
    return {"status": "UP"}
