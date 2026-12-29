from fastapi import FastAPI

app = FastAPI(title="Recall Radar agent API")


@app.get("/health/live")
def live() -> dict[str, str]:
    """The process is running. This must not check other services."""
    return {"status": "UP"}
