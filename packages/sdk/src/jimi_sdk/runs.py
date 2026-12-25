from collections.abc import Collection, Sequence
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, JsonValue

from jimi_sdk.models import ModelMessage


class RunStatus(StrEnum):
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    INTERRUPTED = "interrupted"
    """Jimi stopped before the run could end."""


class RunRequest(BaseModel):
    """The request as it left Jimi, without the messages, the system prompt and the headers."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    path: str
    fields: dict[str, JsonValue]
    can_rebuild: bool
    """Whether these fields and the messages together make exactly the body that was sent."""


class RequestField(BaseModel):
    name: str
    """In the provider's own words. A dot leads into a nested field."""
    meaning: str | None
    """The same word for every provider, for example ``max_tokens``. ``None`` if not known."""
    value: JsonValue = None


class RequestDetails(BaseModel):
    path: str
    fields: list[RequestField]
    not_sent: list[RequestField]
    """Common fields that the request did not have."""
    body: dict[str, JsonValue] | None
    """The whole body, with the messages. ``None`` if it cannot be rebuilt exactly."""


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
