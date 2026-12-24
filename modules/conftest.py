"""Fixtures for every module's tests, so that no module has to import the core."""

import asyncio
import threading
import time
from collections.abc import Iterator

import httpx2
import pytest
import uvicorn
from database_guard import make_settings, read_test_database_url
from fastapi.testclient import TestClient
from jimi_core.app import create_app
from jimi_core.database import create_engine
from jimi_core.gateway import ModelService
from jimi_core.migrate import migrate_all
from jimi_core.modules import load_modules
from sqlalchemy import URL
from sqlalchemy.schema import DropSchema


async def _drop_schemas(url: URL) -> None:
    engine = create_engine(url)
    installed = load_modules(engine, ModelService(engine, make_settings(url)))
    try:
        async with engine.begin() as connection:
            for schema in ["core", *(module.id for module in installed)]:
                await connection.execute(DropSchema(schema, cascade=True, if_exists=True))
    finally:
        await engine.dispose()


@pytest.fixture(scope="session")
def _migrated_url() -> URL:  # pyright: ignore[reportUnusedFunction]
    url = read_test_database_url()
    asyncio.run(_drop_schemas(url))
    failed = migrate_all(make_settings(url))
    if failed:
        pytest.fail(f"These modules could not be migrated: {failed}")
    return url


@pytest.fixture
def client(_migrated_url: URL) -> Iterator[TestClient]:
    """The real app on the test database, with every module in this folder."""
    app = create_app(make_settings(_migrated_url, jimi_test_model=True))
    with TestClient(app, base_url="http://127.0.0.1") as test_client:
        yield test_client


@pytest.fixture
def live(_migrated_url: URL) -> Iterator[httpx2.Client]:
    """The same app behind a real HTTP server. ``client`` cannot see a response in parts."""
    app = create_app(make_settings(_migrated_url, jimi_test_model=True))
    server = uvicorn.Server(uvicorn.Config(app, port=0, log_config=None))
    thread = threading.Thread(target=server.run)
    thread.start()
    try:
        deadline = time.monotonic() + 10
        while not server.started:
            if not thread.is_alive() or time.monotonic() > deadline:
                pytest.fail("The server did not start.")
            time.sleep(0.02)
        port = server.servers[0].sockets[0].getsockname()[1]
        with httpx2.Client(base_url=f"http://127.0.0.1:{port}", timeout=10) as http:
            yield http
    finally:
        server.should_exit = True
        thread.join(10)
