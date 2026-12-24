import asyncio
from collections.abc import AsyncIterator
from enum import StrEnum
from typing import Annotated, Literal, Protocol
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class _Contract(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ModelMessage(_Contract):
    role: Literal["system", "user", "assistant"]
    content: str


class ModelRequest(_Contract):
    """One call to the model that the owner has connected. Modules do not choose the model."""

    messages: tuple[ModelMessage, ...] = Field(min_length=1)
    run_id: UUID = Field(default_factory=uuid4)
    """The run's id, chosen by the caller so that it can be stored before the call starts."""


class ModelErrorCode(StrEnum):
    NOT_CONFIGURED = "not_configured"
    MISSING_KEY = "missing_key"
    WRONG_KEY = "wrong_key"
    OPENAI_KEY_NOT_USED = "openai_key_not_used"
    """A custom address refused the call, and only the key for OpenAI itself is set."""
    UNKNOWN_MODEL = "unknown_model"
    RATE_LIMITED = "rate_limited"
    NO_CREDIT = "no_credit"
    TOO_LONG = "too_long"
    REJECTED = "rejected"
    NETWORK = "network"
    TIMEOUT = "timeout"
    PROVIDER_ERROR = "provider_error"
    INTERNAL = "internal"


class ModelDelta(_Contract):
    type: Literal["delta"] = "delta"
    text: str


class ModelCompleted(_Contract):
    type: Literal["completed"] = "completed"
    finish_reason: str | None = None
    """``stop``, ``length`` when the answer was cut short, or the provider's own word."""
    input_tokens: int | None = None
    """As reported by the provider. ``None`` means unknown; it is never estimated."""
    output_tokens: int | None = None


class ModelFailed(_Contract):
    type: Literal["failed"] = "failed"
    code: ModelErrorCode
    message: str
    """Safe to show to a person: never holds a secret or a raw provider response."""


class ModelCancelled(_Contract):
    type: Literal["cancelled"] = "cancelled"


ModelEvent = Annotated[
    ModelDelta | ModelCompleted | ModelFailed | ModelCancelled,
    Field(discriminator="type"),
]


class ModelState(_Contract):
    """Which model is connected, and what stops it from being used, if anything."""

    model: str | None = None
    is_test: bool = False
    """True for the built-in test model, whose answers mean nothing."""
    problem: Literal[ModelErrorCode.NOT_CONFIGURED, ModelErrorCode.MISSING_KEY] | None = None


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
    async def state(self) -> ModelState: ...

    def stream(
        self, request: ModelRequest, *, cancellation: CancellationToken
    ) -> AsyncIterator[ModelEvent]:
        """Stream one answer.

        Yields any number of ``delta`` events, then exactly one of ``completed``,
        ``failed`` or ``cancelled``, and nothing after it. Provider errors arrive as
        ``failed`` and are not raised. A cancelled token ends the stream with
        ``cancelled``. Leaving the stream early also ends the call.
        """
        ...
