"""Database helpers."""

from dataclasses import dataclass

import psycopg


@dataclass(frozen=True)
class DatabaseStatus:
    """Result of a database health check."""

    reachable: bool
    pgvector_version: str | None = None
    error: str | None = None


def check_database(database_url: str, timeout_seconds: int = 3) -> DatabaseStatus:
    """Connect to Postgres and report whether the pgvector extension is installed."""
    try:
        with psycopg.connect(database_url, connect_timeout=timeout_seconds) as conn:
            row = conn.execute(
                "SELECT extversion FROM pg_extension WHERE extname = 'vector'"
            ).fetchone()
    except psycopg.Error as exc:
        # Only the exception type: the message can contain the connection string.
        return DatabaseStatus(reachable=False, error=type(exc).__name__)
    return DatabaseStatus(reachable=True, pgvector_version=row[0] if row else None)
