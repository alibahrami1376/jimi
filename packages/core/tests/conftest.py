import asyncio

import pytest
from database_guard import read_test_database_url
from jimi_core.database import create_engine
from jimi_core.migrate import upgrade
from jimi_core.tables import metadata
from sqlalchemy import URL, text
from sqlalchemy.exc import ProgrammingError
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


@pytest.fixture(scope="session")
def _first_empty(database_url: URL) -> URL:  # pyright: ignore[reportUnusedFunction]
    """Whatever an earlier version of the tables left behind goes first."""
    asyncio.run(drop_schemas(database_url, "core"))
    return database_url


async def _empty_core(url: URL) -> None:
    engine = create_engine(url)
    try:
        async with engine.begin() as connection:
            await connection.execute(text(f"TRUNCATE {', '.join(metadata.tables)}"))
            for schema in ("good", "greedy"):
                await connection.execute(DropSchema(schema, cascade=True, if_exists=True))
    finally:
        await engine.dispose()


@pytest.fixture
def migrated_url(_first_empty: URL) -> URL:
    """The test database with empty core tables, migrated once and then only emptied."""
    try:
        asyncio.run(_empty_core(_first_empty))
    except ProgrammingError:  # another test dropped the tables
        asyncio.run(drop_schemas(_first_empty, "core"))
        upgrade(_first_empty)
    return _first_empty
