from collections.abc import Collection, Sequence
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict

from jimi_sdk.models import ModelMessage
from jimi_sdk.requests import RequestDetails, RunRequest


class RunStatus(StrEnum):
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    INTERRUPTED = "interrupted"
    """Jimi stopped before the run could end."""


class Run(BaseModel):
    """The record of one model call. It never holds the text that was sent or received."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: UUID
    connection: str
    model: str
    address: str | None = None
    """Only for a custom address. The providers' own addresses are fixed."""
    status: RunStatus
    error: str | None = None
    started_at: AwareDatetime
    duration_ms: int | None = None
    first_chunk_ms: int | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    finish_reason: str | None = None
    request: RunRequest | None = None
    """``None`` when no request was sent or it was not recorded, and for the test model."""


class RunReader(Protocol):
    """Read-only access to the module's own runs."""

    async def get(self, run_id: UUID) -> Run | None: ...

    async def get_many(self, run_ids: Collection[UUID]) -> dict[UUID, Run]:
        """Return the runs by id, read in one go. Unknown ids are left out."""
        ...

    async def list_recent(self, *, limit: int = 50) -> list[Run]:
        """Return runs, newest first."""
        ...

    def describe_request(self, run: Run, messages: Sequence[ModelMessage]) -> RequestDetails | None:
        """Explain what the run sent. ``messages`` are the ones it was called with.

        The core does not keep them, so a module that wants to show them keeps them itself.
        """
        ...
