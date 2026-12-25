"""Keeps one record per model call, without the text of the call."""

import asyncio
import logging
from collections.abc import Collection, Mapping, Sequence
from datetime import UTC, datetime
from uuid import UUID

from jimi_sdk import ModelMessage, RequestDetails, Run, RunStatus
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncEngine

from jimi_core.connections import Connection
from jimi_core.database import DatabaseUnavailableError, core_transaction
from jimi_core.requests import describe
from jimi_core.tables import runs

logger = logging.getLogger(__name__)

RUN_COLUMNS = [runs.c[name] for name in Run.model_fields]


class RunRecorder:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine
        self._recovered = False
        self._lock = asyncio.Lock()

    async def recover(self) -> None:
        """Once per start: a run still open in the database belonged to a process that died."""
        async with self._lock:
            if self._recovered:
                return
            async with core_transaction(self._engine) as connection:
                await connection.execute(
                    update(runs)
                    .where(runs.c.status == RunStatus.RUNNING)
                    .values(status=RunStatus.INTERRUPTED)
                )
            self._recovered = True

    async def start(self, run_id: UUID, module_id: str, model: Connection) -> None:
        await self.recover()
        async with core_transaction(self._engine) as connection:
            await connection.execute(
                runs.insert().values(
                    id=run_id,
                    module_id=module_id,
                    connection=model.type.value,
                    model=model.model,
                    address=model.address,
                    status=RunStatus.RUNNING,
                    started_at=datetime.now(UTC),
                )
            )

    async def finish(
        self,
        run_id: UUID,
        status: RunStatus,
        **details: str | int | Mapping[str, object] | None,
    ) -> None:
        try:
            async with core_transaction(self._engine) as connection:
                await connection.execute(
                    update(runs).where(runs.c.id == run_id).values(status=status, **details)
                )
        except DatabaseUnavailableError:
            # The answer itself is fine. The next start marks the run as interrupted.
            logger.error("The end of run %s could not be recorded", run_id)


class RecentRun(Run):
    module_id: str


async def list_all_recent(engine: AsyncEngine, *, limit: int) -> list[RecentRun]:
    """Return the runs of every module, newest first."""
    query = (
        select(*RUN_COLUMNS, runs.c.module_id)
        .order_by(runs.c.started_at.desc(), runs.c.id)
        .limit(limit)
    )
    async with core_transaction(engine) as connection:
        rows = (await connection.execute(query)).mappings().all()
    return [RecentRun.model_validate(dict(row)) for row in rows]


class ModuleRuns:
    """Implements ``jimi_sdk.RunReader`` for one module."""

    def __init__(self, engine: AsyncEngine, module_id: str) -> None:
        self._engine = engine
        self._query = select(*RUN_COLUMNS).where(runs.c.module_id == module_id)

    async def get(self, run_id: UUID) -> Run | None:
        async with core_transaction(self._engine) as connection:
            rows = await connection.execute(self._query.where(runs.c.id == run_id))
            row = rows.mappings().first()
        return Run.model_validate(dict(row)) if row else None

    async def get_many(self, run_ids: Collection[UUID]) -> dict[UUID, Run]:
        if not run_ids:
            return {}
        async with core_transaction(self._engine) as connection:
            rows = await connection.execute(self._query.where(runs.c.id.in_(run_ids)))
            found = [Run.model_validate(dict(row)) for row in rows.mappings()]
        return {run.id: run for run in found}

    async def list_recent(self, *, limit: int = 50) -> list[Run]:
        query = self._query.order_by(runs.c.started_at.desc(), runs.c.id).limit(limit)
        async with core_transaction(self._engine) as connection:
            rows = (await connection.execute(query)).mappings().all()
        return [Run.model_validate(dict(row)) for row in rows]

    def describe_request(self, run: Run, messages: Sequence[ModelMessage]) -> RequestDetails | None:
        return describe(run.request, messages)
