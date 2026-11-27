"""FastAPI application entry point. Run with: uvicorn api.main:app --reload"""

from collections.abc import Callable
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Response, status
from pydantic import BaseModel

from api.config import Settings, get_settings
from api.db import DatabaseStatus, check_database

app = FastAPI(title="ask-studyreg", version="0.1.0")

DatabaseChecker = Callable[[], DatabaseStatus]


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["ok", "unreachable"]
    pgvector: str | None


def get_database_checker(
    settings: Annotated[Settings, Depends(get_settings)],
) -> DatabaseChecker:
    """Dependency that returns a function checking the real database.

    Tests override this to avoid needing Postgres.
    """
    return lambda: check_database(settings.database_url)


@app.get("/health", response_model=HealthResponse)
def health(
    response: Response,
    checker: Annotated[DatabaseChecker, Depends(get_database_checker)],
) -> HealthResponse:
    """Report whether the API is up and can reach Postgres with pgvector."""
    db = checker()
    healthy = db.reachable and db.pgvector_version is not None
    if not healthy:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse(
        status="ok" if healthy else "degraded",
        database="ok" if db.reachable else "unreachable",
        pgvector=db.pgvector_version,
    )
