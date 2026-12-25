import asyncio
from collections.abc import AsyncIterator
from enum import StrEnum
from typing import Annotated, Literal, Protocol
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from jimi_sdk.requests import RequestDetails


class _Contract(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ModelMessage(_Contract):
    role: Literal["system", "user", "assistant"]
    content: str


type OptionName = Literal["temperature", "top_p", "max_tokens", "stop"]


class GenerationOptions(_Contract):
    """How the model should answer. What is not set is not sent.

    Providers and models accept different values. ``ModelState.options`` has the known limits.
    """

    temperature: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    top_p: float | None = Field(default=None, ge=0, le=1)
    max_tokens: int | None = Field(default=None, ge=1)
    """The longest reply, in tokens."""
    stop: tuple[Annotated[str, Field(min_length=1)], ...] = ()
    """Texts that end the reply where they would appear."""


class ModelRequest(_Contract):
    """One call to the model that the owner has connected. Modules do not choose the model."""

    messages: tuple[ModelMessage, ...] = Field(min_length=1)
    options: GenerationOptions = GenerationOptions()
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
    OPTION_NOT_ACCEPTED = "option_not_accepted"
    """The provider, its library or its limits refuse one of the request's options."""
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
    options: tuple[OptionName, ...] = ()
    """With ``option_not_accepted``: which ones."""


class ModelCancelled(_Contract):
    type: Literal["cancelled"] = "cancelled"


ModelEvent = Annotated[
    ModelDelta | ModelCompleted | ModelFailed | ModelCancelled,
    Field(discriminator="type"),
]


class OptionRule(_Contract):
    """What a provider documents about one option. A single model may accept less."""

    option: OptionName
    name: str
    """The provider's own name for it."""
    maximum: float | None = None
    max_items: int | None = None
    note: Literal["always_sent", "ignored_by_some"] | None = None
    """``always_sent``: the provider requires it, so a value goes out even when it is not set.
    ``ignored_by_some``: newer models ignore it and do not say so."""


class RequestPreview(_Contract):
    """What a request would hold. Making it sends nothing."""

    details: RequestDetails | None = None
    """``None`` for the test model, without a connection, or with a problem."""
    problem: ModelFailed | None = None


class ModelState(_Contract):
    """Which model is connected, and what stops it from being used, if anything."""

    model: str | None = None
    is_test: bool = False
    """True for the built-in test model, whose answers mean nothing."""
    problem: Literal[ModelErrorCode.NOT_CONFIGURED, ModelErrorCode.MISSING_KEY] | None = None
    options: tuple[OptionRule, ...] = ()
    """The options of this kind of connection. The test model has none, and ignores them all."""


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

    async def preview(self, request: ModelRequest) -> RequestPreview:
        """Build the request in full and stop before it leaves. Needs no key and costs nothing."""
        ...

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
