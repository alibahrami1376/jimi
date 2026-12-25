import logging
from collections.abc import AsyncGenerator, Iterable
from contextlib import asynccontextmanager
from importlib.metadata import EntryPoint

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from jimi_core import health, model_api, modules_api, runs_api, settings_api
from jimi_core.config import Settings, load_settings
from jimi_core.database import DatabaseUnavailableError, create_engine
from jimi_core.gateway import ModelService
from jimi_core.logs import configure_logging
from jimi_core.modules import ModuleGate, ModuleManager, load_modules
from jimi_core.security import LocalOnlyMiddleware

logger = logging.getLogger(__name__)


async def _database_unavailable(_: Request, __: Exception) -> JSONResponse:
    return JSONResponse({"detail": "The database is not reachable or not migrated."}, 503)


def create_app(
    settings: Settings | None = None, module_entry_points: Iterable[EntryPoint] | None = None
) -> FastAPI:
    """Build the server. ``module_entry_points`` replaces the installed modules in tests."""
    settings = settings or load_settings()
    configure_logging(settings.secrets)
    engine = create_engine(settings.sqlalchemy_url)
    models = ModelService(engine, settings)
    manager = ModuleManager(engine, load_modules(engine, models, module_entry_points))

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        try:
            await models.runs.recover()
        except DatabaseUnavailableError:
            logger.warning("Open runs will be checked before the next model call")
        yield
        await engine.dispose()

    app = FastAPI(title="Jimi", lifespan=lifespan)
    app.state.settings = settings
    app.state.engine = engine
    app.state.models = models
    app.state.modules = manager
    app.add_middleware(LocalOnlyMiddleware)
    app.add_exception_handler(DatabaseUnavailableError, _database_unavailable)
    app.include_router(health.router)
    app.include_router(settings_api.router)
    app.include_router(model_api.router)
    app.include_router(modules_api.router)
    app.include_router(runs_api.router)
    for module in manager.modules:
        if module.app:
            app.mount(f"/api/modules/{module.id}", ModuleGate(manager, module.id, module.app))
    return app
