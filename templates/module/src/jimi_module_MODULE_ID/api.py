from fastapi import APIRouter
from jimi_sdk import ModuleDatabase
from pydantic import BaseModel
from sqlalchemy import Column, DateTime, Integer, MetaData, Table, func, insert, select

# No schema is named: inside a module's transaction, tables are the module's own.
clicks = Table(
    "clicks",
    MetaData(),
    Column("id", Integer, primary_key=True),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
)


class ClickCount(BaseModel):
    count: int


def create_router(database: ModuleDatabase) -> APIRouter:
    router = APIRouter()

    @router.get("/clicks")
    async def count_clicks() -> ClickCount:  # pyright: ignore[reportUnusedFunction]
        async with database.transaction() as connection:
            count = await connection.scalar(select(func.count()).select_from(clicks))
        return ClickCount(count=count or 0)

    @router.post("/clicks", status_code=201)
    async def add_click() -> ClickCount:  # pyright: ignore[reportUnusedFunction]
        async with database.transaction() as connection:
            await connection.execute(insert(clicks))
            count = await connection.scalar(select(func.count()).select_from(clicks))
        return ClickCount(count=count or 0)

    return router
