import asyncio

from alembic import command
from alembic.config import Config
from jimi_core.database import create_engine
from sqlalchemy import URL, text


async def query(url: URL, sql: str) -> list[tuple[str, ...]]:
    engine = create_engine(url)
    try:
        async with engine.begin() as connection:
            result = await connection.execute(text(sql))
            return [tuple(row) for row in result] if result.returns_rows else []
    finally:
        await engine.dispose()


def test_migrates_an_empty_database(database_url: URL) -> None:
    asyncio.run(query(database_url, "DROP SCHEMA IF EXISTS core CASCADE"))
    config = Config("alembic.ini")
    config.attributes["url"] = database_url

    command.upgrade(config, "head")
    command.upgrade(config, "head")

    tables = asyncio.run(
        query(
            database_url,
            "SELECT table_schema, table_name FROM information_schema.tables"
            " WHERE table_name = 'alembic_version'",
        )
    )
    assert tables == [("core", "alembic_version")]
    assert asyncio.run(query(database_url, "SELECT version_num FROM core.alembic_version")) == [
        ("0001",)
    ]
