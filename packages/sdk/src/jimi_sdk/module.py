from pathlib import Path
from typing import Protocol, runtime_checkable

from fastapi import APIRouter

from jimi_sdk.manifest import ModuleManifest


class ModuleContext(Protocol):
    """What the core offers a module while the module registers itself."""

    def add_router(self, router: APIRouter) -> None:
        """Publish HTTP routes. The core chooses the prefix they are served under."""
        ...

    def add_migrations(self, location: Path, *, schema: str) -> None:
        """Add a folder of Alembic migrations whose tables live only in ``schema``."""
        ...


@runtime_checkable
class Module(Protocol):
    @property
    def manifest(self) -> ModuleManifest: ...

    def register(self, context: ModuleContext) -> None:
        """Declare routes and migrations. Must not do any I/O."""
        ...
