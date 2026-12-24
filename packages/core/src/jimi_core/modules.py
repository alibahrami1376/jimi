"""Finds installed modules, and keeps track of which ones are switched on."""

import asyncio
import logging
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from importlib.metadata import EntryPoint, entry_points
from pathlib import Path

from fastapi import APIRouter, FastAPI
from jimi_sdk import (
    ModelGateway,
    Module,
    ModuleDatabase,
    ModuleManifest,
    RunReader,
    SettingsStore,
)
from jimi_sdk.manifest import Permission
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send
from starlette.websockets import WebSocketClose

from jimi_core import tables
from jimi_core.database import SchemaDatabase, core_transaction
from jimi_core.gateway import ModelService, ModuleModels
from jimi_core.module_settings import ModuleSettings
from jimi_core.runs import ModuleRuns

ENTRY_POINT_GROUP = "jimi.modules"

logger = logging.getLogger(__name__)


class ModuleError(StrEnum):
    """Why a module cannot run. The log has the details; these are safe to show."""

    IMPORT_FAILED = "import_failed"
    INVALID = "invalid"
    INCOMPATIBLE_SDK = "incompatible_sdk"
    DUPLICATE_ID = "duplicate_id"
    REGISTER_FAILED = "register_failed"


@dataclass(frozen=True)
class InstalledModule:
    id: str
    name: str
    version: str | None = None
    error: ModuleError | None = None
    app: ASGIApp | None = None
    migrations: Path | None = None


class _Context:
    """Implements ``jimi_sdk.ModuleContext`` by collecting what a module declares."""

    def __init__(self, manifest: ModuleManifest, engine: AsyncEngine, models: ModelService) -> None:
        self._id = manifest.id
        self._permissions = manifest.permissions
        self._engine = engine
        self._models = models
        self.database: ModuleDatabase = SchemaDatabase(engine, manifest.id)
        # A separate app keeps one module's routes and handlers away from the others.
        self.app = FastAPI(title=manifest.name, version=manifest.version)
        self.migrations: Path | None = None

    def _require(self, permission: Permission) -> None:
        if permission not in self._permissions:
            raise PermissionError(f"the manifest of {self._id!r} does not ask for {permission!r}")

    @property
    def models(self) -> ModelGateway:
        self._require("models:use")
        return ModuleModels(self._models, self._id)

    @property
    def runs(self) -> RunReader:
        self._require("runs:read")
        return ModuleRuns(self._engine, self._id)

    @property
    def settings(self) -> SettingsStore:
        self._require("settings:use")
        return ModuleSettings(self._engine, self._id)

    def add_router(self, router: APIRouter) -> None:
        self.app.include_router(router)

    def add_migrations(self, location: Path, *, schema: str) -> None:
        if schema != self._id:
            raise ValueError(f"schema must be {self._id!r}")
        if self.migrations:
            raise ValueError("add_migrations may be called only once")
        if not location.is_dir():
            raise ValueError(f"no such folder: {location}")
        self.migrations = location


def _load(entry_point: EntryPoint, engine: AsyncEngine, models: ModelService) -> InstalledModule:
    id = entry_point.name
    try:
        module = entry_point.load()
    except Exception, SystemExit:
        logger.exception("Module %s could not be imported", id)
        return InstalledModule(id, id, error=ModuleError.IMPORT_FAILED)

    manifest = getattr(module, "manifest", None)
    if not isinstance(module, Module) or not isinstance(manifest, ModuleManifest):
        logger.error("Module %s does not provide a jimi_sdk.Module", id)
        return InstalledModule(id, id, error=ModuleError.INVALID)
    if manifest.id != id:
        logger.error("Module %s calls itself %s in its manifest", id, manifest.id)
        return InstalledModule(id, manifest.name, manifest.version, ModuleError.INVALID)
    if not manifest.supports_sdk():
        logger.error("Module %s needs jimi-sdk %s", id, manifest.sdk_version)
        return InstalledModule(id, manifest.name, manifest.version, ModuleError.INCOMPATIBLE_SDK)

    try:
        context = _Context(manifest, engine, models)
        module.register(context)
    except Exception, SystemExit:
        logger.exception("Module %s could not be registered", id)
        return InstalledModule(id, manifest.name, manifest.version, ModuleError.REGISTER_FAILED)
    return InstalledModule(
        id, manifest.name, manifest.version, app=context.app, migrations=context.migrations
    )


def load_modules(
    engine: AsyncEngine, models: ModelService, found: Iterable[EntryPoint] | None = None
) -> list[InstalledModule]:
    """Load every installed module, sorted by id. A broken one is marked, never raised."""
    by_id: defaultdict[str, list[EntryPoint]] = defaultdict(list)
    for entry_point in entry_points(group=ENTRY_POINT_GROUP) if found is None else found:
        by_id[entry_point.name].append(entry_point)

    modules: list[InstalledModule] = []
    for id, candidates in sorted(by_id.items()):
        if len(candidates) == 1:
            modules.append(_load(candidates[0], engine, models))
        else:
            # Picking one would depend on install order, so none of them runs.
            logger.error("Module id %s is used by %d packages", id, len(candidates))
            modules.append(InstalledModule(id, id, error=ModuleError.DUPLICATE_ID))
    return modules


class ModuleManager:
    def __init__(self, engine: AsyncEngine, modules: Iterable[InstalledModule]) -> None:
        self._engine = engine
        self._modules = {module.id: module for module in modules}
        self._switched: dict[str, bool] | None = None
        self._lock = asyncio.Lock()

    @property
    def modules(self) -> list[InstalledModule]:
        return list(self._modules.values())

    def get(self, id: str) -> InstalledModule | None:
        return self._modules.get(id)

    async def is_enabled(self, id: str) -> bool:
        """Read the database once, when it first answers, and memory from then on."""
        async with self._lock:
            if self._switched is None:
                async with core_transaction(self._engine) as connection:
                    rows = await connection.execute(
                        select(tables.modules.c.id, tables.modules.c.enabled)
                    )
                    self._switched = {row.id: row.enabled for row in rows}
            return self._switched.get(id, True)

    async def set_enabled(self, id: str, enabled: bool) -> None:
        await self.is_enabled(id)  # make sure the other states are loaded
        async with self._lock:
            async with core_transaction(self._engine) as connection:
                values = {"enabled": enabled}
                await connection.execute(
                    insert(tables.modules)
                    .values(id=id, **values)
                    .on_conflict_do_update(index_elements=["id"], set_=values)
                )
            assert self._switched is not None  # noqa: S101  # loaded above, never unloaded
            self._switched[id] = enabled


class ModuleGate:
    """Serves a module's routes, or 404 for all of them while it is switched off."""

    def __init__(self, manager: ModuleManager, id: str, app: ASGIApp) -> None:
        self._manager = manager
        self._id = id
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if await self._manager.is_enabled(self._id):
            await self._app(scope, receive, send)
        elif scope["type"] == "websocket":
            await WebSocketClose()(scope, receive, send)
        else:
            await JSONResponse({"detail": "Not Found"}, 404)(scope, receive, send)
