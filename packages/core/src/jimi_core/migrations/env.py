import asyncio

from alembic import context
from jimi_core.config import load_settings
from jimi_core.database import create_engine
from jimi_core.logs import configure_logging
from sqlalchemy import URL, Connection, text

SCHEMA = "core"


def migrate(connection: Connection) -> None:
    # Alembic needs the schema before it can create its version table there.
    connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))
    connection.commit()
    context.configure(connection=connection, version_table_schema=SCHEMA)
    with context.begin_transaction():
        context.run_migrations()


async def run(url: URL) -> None:
    engine = create_engine(url)
    try:
        async with engine.connect() as connection:
            await connection.run_sync(migrate)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    raise SystemExit("Offline migrations are not supported.")

# Tests pass their own URL; the command line uses DATABASE_URL.
database_url: URL = context.config.attributes.get("url") or load_settings().sqlalchemy_url
configure_logging(database_url)
asyncio.run(run(database_url))
