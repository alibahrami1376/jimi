"""Runs the core's migrations, or one module's. Each owner has its own schema."""

import asyncio

from alembic import context
from jimi_core.config import load_settings
from jimi_core.database import create_engine
from jimi_core.logs import configure_logging
from jimi_core.tables import metadata
from sqlalchemy import URL, Connection, text
from sqlalchemy.schema import CreateSchema

# jimi_core.migrate sets both. The alembic command line leaves them out and means the core.
schema: str = context.config.attributes.get("schema", "core")
database_url: URL = context.config.attributes.get("url") or load_settings().sqlalchemy_url


def foreign_tables(connection: Connection) -> set[tuple[str, str]]:
    """Every table outside this owner's schema."""
    rows = connection.execute(
        text("SELECT schemaname, tablename FROM pg_tables WHERE schemaname <> :schema"),
        {"schema": schema},
    )
    return {(row.schemaname, row.tablename) for row in rows}


def migrate(connection: Connection) -> None:
    # Alembic needs the schema before it can create its version table there.
    connection.execute(CreateSchema(schema, if_not_exists=True))
    connection.execute(text("SELECT set_config('search_path', :schema, false)"), {"schema": schema})
    connection.commit()
    context.configure(connection=connection, version_table_schema=schema, target_metadata=metadata)
    with context.begin_transaction():
        before = foreign_tables(connection)
        context.run_migrations()
        if foreign_tables(connection) != before:
            # Raising here rolls the whole run back.
            raise RuntimeError(f"A migration of {schema!r} changed tables outside its schema.")


async def run(url: URL) -> None:
    engine = create_engine(url)
    try:
        async with engine.connect() as connection:
            await connection.run_sync(migrate)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    raise SystemExit("Offline migrations are not supported.")

configure_logging([database_url.password or ""])
asyncio.run(run(database_url))
