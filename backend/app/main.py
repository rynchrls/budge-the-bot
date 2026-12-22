import os

import psycopg
from fastapi import FastAPI, Response

from app.api import router

app = FastAPI(title="Budge the Bot")
app.include_router(router)


@app.get("/")
def hello() -> dict[str, str]:
    return {"message": "Hello from Budge the Bot"}


@app.get("/health")
def health(response: Response) -> dict[str, str]:
    if database_is_ready():
        return {"status": "ok", "database": "ok"}
    response.status_code = 503
    return {"status": "error", "database": "unavailable"}


def database_is_ready() -> bool:
    """Check that Postgres answers and pgvector is installed."""
    try:
        with psycopg.connect(
            os.environ["DATABASE_URL"], connect_timeout=3
        ) as connection:
            row = connection.execute(
                "SELECT 1 FROM pg_extension WHERE extname = 'vector'"
            ).fetchone()
    except psycopg.OperationalError:
        return False
    return row is not None
