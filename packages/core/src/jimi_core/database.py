import asyncio
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy import URL, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine

logger = logging.getLogger(__name__)


class DatabaseUnavailableError(Exception):
    """The core's own tables cannot be used: no connection, or not migrated yet."""


def create_engine(url: URL) -> AsyncEngine:
    """Build an engine. Nothing connects until it is first used."""
    return create_async_engine(url, pool_pre_ping=True, hide_parameters=True)


async def is_reachable(engine: AsyncEngine, *, timeout_seconds: float = 2) -> bool:
    try:
        async with asyncio.timeout(timeout_seconds), engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    except Exception as error:  # any failure means "unreachable" to the caller
        logger.warning("Database check failed: %s", type(error).__name__)
        return False
    return True


@asynccontextmanager
async def core_transaction(engine: AsyncEngine) -> AsyncGenerator[AsyncConnection]:
    try:
        async with asyncio.timeout(3), engine.begin() as connection:
            yield connection
    except (OSError, SQLAlchemyError) as error:  # TimeoutError is an OSError
        logger.warning("Core tables are unavailable: %s", type(error).__name__)
        raise DatabaseUnavailableError from error


class SchemaDatabase:
    """Implements ``jimi_sdk.ModuleDatabase`` for one module's schema."""

    def __init__(self, engine: AsyncEngine, schema: str) -> None:
        self._engine = engine
        self._schema = schema

    @asynccontextmanager
    async def transaction(self) -> AsyncGenerator[AsyncConnection]:
        async with self._engine.begin() as connection:
            await connection.execute(
                text("SELECT set_config('search_path', :schema, true)"), {"schema": self._schema}
            )
            yield connection
