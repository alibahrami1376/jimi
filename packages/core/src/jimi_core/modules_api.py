from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from jimi_core.modules import InstalledModule, ModuleError, ModuleManager

router = APIRouter(prefix="/api/modules")


class ModuleInfo(BaseModel):
    id: str
    name: str
    version: str | None
    state: Literal["enabled", "disabled", "failed"]
    error: ModuleError | None


class ModuleChange(BaseModel):
    enabled: bool


async def _describe(manager: ModuleManager, module: InstalledModule) -> ModuleInfo:
    if module.error:
        state = "failed"
    else:
        state = "enabled" if await manager.is_enabled(module.id) else "disabled"
    return ModuleInfo(
        id=module.id, name=module.name, version=module.version, state=state, error=module.error
    )


@router.get("")
async def list_modules(request: Request) -> list[ModuleInfo]:
    manager: ModuleManager = request.app.state.modules
    return [await _describe(manager, module) for module in manager.modules]


@router.patch("/{id}")
async def change_module(id: str, change: ModuleChange, request: Request) -> ModuleInfo:
    manager: ModuleManager = request.app.state.modules
    module = manager.get(id)
    if module is None:
        raise HTTPException(404)
    if module.error:
        raise HTTPException(409, "This module failed to load, so it cannot be switched.")
    await manager.set_enabled(id, change.enabled)
    return await _describe(manager, module)
