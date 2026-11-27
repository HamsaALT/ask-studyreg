import pytest
from fastapi.testclient import TestClient

from api.config import get_settings
from api.db import DatabaseStatus, check_database
from api.main import app, get_database_checker


@pytest.fixture
def client():
    yield TestClient(app)
    app.dependency_overrides.clear()


def use_fake_database(status: DatabaseStatus) -> None:
    app.dependency_overrides[get_database_checker] = lambda: lambda: status


def test_health_ok(client):
    use_fake_database(DatabaseStatus(reachable=True, pgvector_version="0.8.0"))
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok", "pgvector": "0.8.0"}


def test_health_database_down(client):
    use_fake_database(DatabaseStatus(reachable=False, error="OperationalError"))
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "unreachable", "pgvector": None}


def test_health_pgvector_missing(client):
    use_fake_database(DatabaseStatus(reachable=True, pgvector_version=None))
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json()["database"] == "ok"
    assert response.json()["pgvector"] is None


def test_check_database_unreachable_returns_status_not_exception():
    # Port 1 on localhost: nothing listens there, so the connection fails fast.
    status = check_database("postgresql://u:p@127.0.0.1:1/db", timeout_seconds=1)
    assert status.reachable is False
    assert status.error is not None
    assert "p@" not in status.error  # never leak the connection string


@pytest.mark.integration
def test_health_against_real_database():
    """Needs `docker compose up -d`. Run with: pytest -m integration"""
    status = check_database(get_settings().database_url)
    assert status.reachable, status.error
    assert status.pgvector_version is not None
