from jimi_sdk import SettingsStore
from pydantic import JsonValue
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine

from jimi_core.database import core_transaction
from jimi_core.tables import module_settings as table


class ModuleSettings(SettingsStore):
    def __init__(self, engine: AsyncEngine, module_id: str) -> None:
        self._engine = engine
        self._module_id = module_id

    async def get(self, key: str) -> JsonValue:
        query = select(table.c.value).where(
            table.c.module_id == self._module_id, table.c.key == key
        )
        async with core_transaction(self._engine) as connection:
            return await connection.scalar(query)

    async def set(self, key: str, value: JsonValue) -> None:
        async with core_transaction(self._engine) as connection:
            await connection.execute(
                insert(table)
                .values(module_id=self._module_id, key=key, value=value)
                .on_conflict_do_update(index_elements=["module_id", "key"], set_={"value": value})
            )

    async def delete(self, key: str) -> None:
        async with core_transaction(self._engine) as connection:
            await connection.execute(
                delete(table).where(table.c.module_id == self._module_id, table.c.key == key)
            )
