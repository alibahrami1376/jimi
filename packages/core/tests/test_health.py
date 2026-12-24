import socket
import time

import pytest
from database_guard import make_settings
from fastapi.testclient import TestClient
from jimi_core.app import create_app
from sqlalchemy import URL


def client_for(url: URL) -> TestClient:
    return TestClient(create_app(make_settings(url), ()), base_url="http://127.0.0.1")


def test_healthy(database_url: URL) -> None:
    with client_for(database_url) as client:
        response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_app_starts_and_reports_when_database_is_down(
    capfd: pytest.CaptureFixture[str],
) -> None:
    # Bound but not listening, so nothing else can answer on this port.
    with socket.socket() as unused:
        unused.bind(("127.0.0.1", 0))
        url = URL.create(
            "postgresql+asyncpg", "jimi", "hunter2", "127.0.0.1", unused.getsockname()[1], "jimi"
        )
        with client_for(url) as client:
            started = time.monotonic()
            response = client.get("/api/health")
            elapsed = time.monotonic() - started
    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "unreachable"}
    assert elapsed < 4
    logs = capfd.readouterr().err
    assert "Database check failed" in logs
    assert "hunter2" not in logs
