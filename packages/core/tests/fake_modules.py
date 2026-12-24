"""Modules that the tests install through made-up entry points."""

from importlib.metadata import EntryPoint
from pathlib import Path

from fastapi import APIRouter
from jimi_sdk import ModuleContext, ModuleManifest
from sqlalchemy import text

MIGRATIONS = Path(__file__).parent / "fake_migrations"


def entry_point(id: str, attribute: str) -> EntryPoint:
    return EntryPoint(id, f"fake_modules:{attribute}", "jimi.modules")


class Good:
    def __init__(self, id: str = "good", sdk_version: str = ">=0.1") -> None:
        self.manifest = ModuleManifest(
            id=id, name=id.title(), version="1.0", sdk_version=sdk_version
        )

    def register(self, context: ModuleContext) -> None:
        router = APIRouter()

        @router.get("/hello")
        async def hello() -> str:  # pyright: ignore[reportUnusedFunction]
            return "hi"

        @router.post("/items")
        async def add_item() -> int:  # pyright: ignore[reportUnusedFunction]
            async with context.database.transaction() as connection:
                await connection.execute(text("INSERT INTO good_items DEFAULT VALUES"))
                count = await connection.scalar(text("SELECT count(*) FROM good.good_items"))
                return count or 0

        context.add_router(router)
        context.add_migrations(MIGRATIONS / self.manifest.id, schema=self.manifest.id)


class FailsToRegister(Good):
    def register(self, context: ModuleContext) -> None:
        raise RuntimeError("secret detail")


class WrongSchema(Good):
    def register(self, context: ModuleContext) -> None:
        context.add_migrations(MIGRATIONS / "good", schema="core")


good = Good()
greedy = Good("greedy")
future_sdk = Good("future", ">=99")
fails_to_register = FailsToRegister("broken")
wrong_schema = WrongSchema("wrong")
not_a_module = object()
