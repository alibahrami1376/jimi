import asyncio

import pytest
from fake_modules import MIGRATIONS
from jimi_core.database import create_engine
from jimi_core.migrate import upgrade
from sqlalchemy import URL, text


async def read(url: URL, sql: str) -> list[tuple[str, ...]]:
    engine = create_engine(url)
    try:
        async with engine.connect() as connection:
            return [tuple(row) for row in await connection.execute(text(sql))]
    finally:
        await engine.dispose()


def tables(url: URL) -> list[tuple[str, ...]]:
    return asyncio.run(
        read(
            url,
            "SELECT schemaname, tablename FROM pg_tables"
            " WHERE schemaname IN ('core', 'good', 'greedy')"
            " OR tablename LIKE '%_items' ORDER BY 1, 2",
        )
    )


CORE = [
    ("core", name) for name in ("alembic_version", "module_settings", "modules", "runs", "settings")
]


def test_migrates_an_empty_database(empty_url: URL) -> None:
    upgrade(empty_url)
    upgrade(empty_url)
    assert tables(empty_url) == CORE
    versions = asyncio.run(read(empty_url, "SELECT version_num FROM core.alembic_version"))
    assert versions == [("0003",)]


def test_module_gets_its_own_schema(migrated_url: URL) -> None:
    upgrade(migrated_url, schema="good", versions=MIGRATIONS / "good")
    assert tables(migrated_url) == [*CORE, ("good", "alembic_version"), ("good", "good_items")]


def test_module_cannot_touch_another_schema(migrated_url: URL) -> None:
    with pytest.raises(RuntimeError, match="outside its schema"):
        upgrade(migrated_url, schema="greedy", versions=MIGRATIONS / "greedy")
    assert tables(migrated_url) == CORE
