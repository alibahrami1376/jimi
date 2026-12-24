from contextlib import AbstractAsyncContextManager
from pathlib import Path
from typing import Protocol, runtime_checkable

from fastapi import APIRouter
from sqlalchemy.ext.asyncio import AsyncConnection

from jimi_sdk.manifest import ModuleManifest
from jimi_sdk.models import ModelGateway
from jimi_sdk.runs import RunReader
from jimi_sdk.settings import SettingsStore


class ModuleDatabase(Protocol):
    def transaction(self) -> AbstractAsyncContextManager[AsyncConnection]:
        """Open a transaction in which table names mean the module's own schema.

        Commits at the end of the block, or rolls back if the block raises.
        """
        ...


class ModuleContext(Protocol):
    """What the core offers a module while the module registers itself.

    ``models``, ``runs`` and ``settings`` raise ``PermissionError`` unless the manifest asks
    for them. All of these are for later: registration may keep them but must not use them.
    """

    @property
    def database(self) -> ModuleDatabase:
        """The module's own tables. Needs no permission."""
        ...

    @property
    def models(self) -> ModelGateway:
        """Needs ``models:use``."""
        ...

    @property
    def runs(self) -> RunReader:
        """Needs ``runs:read``. Shows only the module's own runs."""
        ...

    @property
    def settings(self) -> SettingsStore:
        """Needs ``settings:use``."""
        ...

    def add_router(self, router: APIRouter) -> None:
        """Publish HTTP routes. The core serves them under ``/api/modules/<module id>``."""
        ...

    def add_migrations(self, location: Path, *, schema: str) -> None:
        """Add the module's one folder of Alembic revisions.

        ``schema`` must be the module id. Revisions may create tables only there.
        """
        ...


@runtime_checkable
class Module(Protocol):
    @property
    def manifest(self) -> ModuleManifest: ...

    def register(self, context: ModuleContext) -> None:
        """Declare routes and migrations. Must not do any I/O."""
        ...
