from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from jimi_core import tables
from jimi_core.database import core_transaction

router = APIRouter(prefix="/api/settings")


class AppSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    theme: Literal["light", "dark", "system"] = "system"


@router.get("")
async def get_settings(request: Request) -> AppSettings:
    async with core_transaction(request.app.state.engine) as connection:
        rows = await connection.execute(
            select(tables.settings.c.key, tables.settings.c.value).where(
                tables.settings.c.key.in_(AppSettings.model_fields)
            )
        )
        return AppSettings.model_validate({row.key: row.value for row in rows})


@router.put("")
async def put_settings(settings: AppSettings, request: Request) -> AppSettings:
    async with core_transaction(request.app.state.engine) as connection:
        for key, value in settings.model_dump().items():
            await connection.execute(
                insert(tables.settings)
                .values(key=key, value=value)
                .on_conflict_do_update(index_elements=["key"], set_={"value": value})
            )
    return settings
