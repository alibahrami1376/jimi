import asyncio
import logging

from sqlalchemy import URL, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

logger = logging.getLogger(__name__)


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
