"""Fixtures for every module's tests, so that no module has to import the core."""

import asyncio
from collections.abc import Iterator

import pytest
from database_guard import read_test_database_url
from fastapi.testclient import TestClient
from jimi_core.app import create_app
from jimi_core.config import Settings
from jimi_core.database import create_engine
from jimi_core.migrate import migrate_all
from jimi_core.modules import load_modules
from pydantic import SecretStr
from sqlalchemy import URL
from sqlalchemy.schema import DropSchema


async def _drop_schemas(url: URL) -> None:
    engine = create_engine(url)
    try:
        async with engine.begin() as connection:
            for schema in ["core", *(module.id for module in load_modules(engine))]:
                await connection.execute(DropSchema(schema, cascade=True, if_exists=True))
    finally:
        await engine.dispose()


@pytest.fixture(scope="session")
def _migrated_url() -> URL:  # pyright: ignore[reportUnusedFunction]
    url = read_test_database_url()
    asyncio.run(_drop_schemas(url))
    failed = migrate_all(url)
    if failed:
        pytest.fail(f"These modules could not be migrated: {failed}")
    return url


@pytest.fixture
def client(_migrated_url: URL) -> Iterator[TestClient]:
    """The real app on the test database, with every module in this folder."""
    secret = SecretStr(_migrated_url.render_as_string(hide_password=False))
    app = create_app(Settings(database_url=secret))
    with TestClient(app, base_url="http://127.0.0.1") as test_client:
        yield test_client
