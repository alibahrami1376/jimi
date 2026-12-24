from enum import StrEnum
from typing import Protocol
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Run(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: UUID
    status: RunStatus
    created_at: AwareDatetime
    finished_at: AwareDatetime | None = None


class RunReader(Protocol):
    """Read-only access to runs."""

    async def get(self, run_id: UUID) -> Run | None: ...

    async def list_recent(self, *, limit: int = 50) -> list[Run]:
        """Return runs, newest first."""
        ...
