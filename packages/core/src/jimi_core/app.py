from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from jimi_core import health
from jimi_core.config import Settings, load_settings
from jimi_core.database import create_engine
from jimi_core.logs import configure_logging


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()
    configure_logging(settings.sqlalchemy_url)
    engine = create_engine(settings.sqlalchemy_url)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        yield
        await engine.dispose()

    app = FastAPI(title="Jimi", lifespan=lifespan)
    app.state.engine = engine
    app.include_router(health.router)
    return app
