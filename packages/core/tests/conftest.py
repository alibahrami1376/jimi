import asyncio

import pytest
from database_guard import read_test_database_url
from jimi_core.database import create_engine
from jimi_core.migrate import upgrade
from sqlalchemy import URL
from sqlalchemy.schema import DropSchema


async def drop_schemas(url: URL, *schemas: str) -> None:
    engine = create_engine(url)
    try:
        async with engine.begin() as connection:
            for schema in schemas:
                await connection.execute(DropSchema(schema, cascade=True, if_exists=True))
    finally:
        await engine.dispose()


@pytest.fixture(scope="session")
def database_url() -> URL:
    return read_test_database_url()


@pytest.fixture
def empty_url(database_url: URL) -> URL:
    """The test database without the schemas these tests create."""
    asyncio.run(drop_schemas(database_url, "core", "good", "greedy"))
    return database_url


@pytest.fixture
def migrated_url(empty_url: URL) -> URL:
    """The test database with fresh, empty core tables."""
    upgrade(empty_url)
    return empty_url
