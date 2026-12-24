"""Puts the model settings from the environment on top of the ones saved in Settings."""

from enum import StrEnum
from typing import NamedTuple

from pydantic import BaseModel, ConfigDict, ValidationError

from jimi_core.config import Settings
from jimi_core.connections import Connection, ConnectionType


class ModelChoice(BaseModel):
    """A connection that may still miss some of its fields."""

    model_config = ConfigDict(frozen=True)

    type: ConnectionType | None = None
    model: str | None = None
    address: str | None = None

    def connection(self) -> Connection | None:
        try:
            return Connection.model_validate(self.model_dump())
        except ValidationError:
            return None


class ChoiceError(StrEnum):
    UNKNOWN_PROVIDER = "unknown_provider"
    TEST_MODEL_OFF = "test_model_off"
    ADDRESS_NOT_USED = "address_not_used"
    BAD_ADDRESS = "bad_address"
    BAD_NAME = "bad_name"


class Environment(NamedTuple):
    choice: ModelChoice
    locked: dict[str, str]
    """The variable that sets each field, by field."""
    error: ChoiceError | None


def _is_valid(model: str, address: str) -> bool:
    values = ModelChoice(type=ConnectionType.OPENAI_COMPATIBLE, model=model, address=address)
    return values.connection() is not None


def read_environment(settings: Settings) -> Environment:
    provider = (settings.jimi_model_provider or "").strip()
    name = (settings.jimi_model_name or "").strip()
    address = (settings.jimi_model_base_url or "").strip()

    locked: dict[str, str] = {}
    if provider:
        locked["type"] = "JIMI_MODEL_PROVIDER"
    elif address:
        # Only this type has an address.
        provider = ConnectionType.OPENAI_COMPATIBLE.value
        locked["type"] = "JIMI_MODEL_BASE_URL"
    if name:
        locked["model"] = "JIMI_MODEL_NAME"
    if address:
        locked["address"] = "JIMI_MODEL_BASE_URL"

    error: ChoiceError | None = None
    if provider and provider not in set(ConnectionType):
        error = ChoiceError.UNKNOWN_PROVIDER
    elif provider == ConnectionType.TEST and not settings.jimi_test_model:
        error = ChoiceError.TEST_MODEL_OFF
    elif address and provider != ConnectionType.OPENAI_COMPATIBLE:
        error = ChoiceError.ADDRESS_NOT_USED
    elif address and not _is_valid("any", address):
        error = ChoiceError.BAD_ADDRESS
    elif name and not _is_valid(name, "http://any"):
        error = ChoiceError.BAD_NAME
    if error:
        # Without the values: a mistyped address may hold a password.
        return Environment(ModelChoice(), locked, error)
    choice = ModelChoice(
        type=ConnectionType(provider) if provider else None,
        model=name or None,
        address=address or None,
    )
    return Environment(choice, locked, None)


def combine(environment: ModelChoice, saved: ModelChoice) -> ModelChoice:
    type = environment.type or saved.type
    has_address = type is ConnectionType.OPENAI_COMPATIBLE
    return ModelChoice(
        type=type,
        model=environment.model or saved.model,
        address=(environment.address or saved.address) if has_address else None,
    )
