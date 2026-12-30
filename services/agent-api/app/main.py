from fastapi import FastAPI

from app.investigations import router

app = FastAPI(title="Recall Radar agent API")
app.include_router(router)


@app.get("/health")
def health() -> dict[str, str]:
    """The process is running. This must not check other services: a problem there would take this
    service away too, although only it can tell the person what is wrong."""
    return {"status": "UP"}
