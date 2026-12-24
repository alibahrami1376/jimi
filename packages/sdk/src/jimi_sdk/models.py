import asyncio
from collections.abc import AsyncIterator
from typing import Annotated, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field


class _Contract(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ModelMessage(_Contract):
    role: Literal["system", "user", "assistant"]
    content: str


class ModelRequest(_Contract):
    model: str = Field(min_length=1)
    messages: tuple[ModelMessage, ...] = Field(min_length=1)


class ModelDelta(_Contract):
    type: Literal["delta"] = "delta"
    text: str


class ModelCompleted(_Contract):
    type: Literal["completed"] = "completed"


class ModelFailed(_Contract):
    type: Literal["failed"] = "failed"
    code: str
    message: str
    """Safe to show to a person: never holds a secret or a raw provider response."""


class ModelCancelled(_Contract):
    type: Literal["cancelled"] = "cancelled"


ModelEvent = Annotated[
    ModelDelta | ModelCompleted | ModelFailed | ModelCancelled,
    Field(discriminator="type"),
]


class CancellationToken:
    """Lets a caller ask a running stream to stop. Cancelling twice is harmless."""

    def __init__(self) -> None:
        self._event = asyncio.Event()

    @property
    def is_cancelled(self) -> bool:
        return self._event.is_set()

    def cancel(self) -> None:
        self._event.set()

    async def wait(self) -> None:
        await self._event.wait()


class ModelGateway(Protocol):
    def stream(
        self, request: ModelRequest, *, cancellation: CancellationToken
    ) -> AsyncIterator[ModelEvent]:
        """Stream one answer.

        Yields any number of ``delta`` events, then exactly one of ``completed``,
        ``failed`` or ``cancelled``, and nothing after it. Provider errors arrive as
        ``failed`` and are not raised. A cancelled token ends the stream with
        ``cancelled``.
        """
        ...
