from fastapi import APIRouter, HTTPException, Request
from jimi_sdk import CancellationToken, ModelErrorCode, ModelFailed, ModelMessage, ModelRequest
from pydantic import BaseModel

from jimi_core.connections import Connection, ConnectionType, key_for
from jimi_core.gateway import ModelService
from jimi_core.model_choice import ChoiceError, ModelChoice

router = APIRouter(prefix="/api/model")


class ConnectionOption(BaseModel):
    type: ConnectionType
    key_variable: str | None
    key_required: bool
    key_set: bool
    """Whether there is a key. The key itself never leaves the server."""


class ModelSettings(BaseModel):
    connection: ModelChoice
    """What is used now. A field is empty while nothing sets it."""
    environment: dict[str, str]
    """Fields that .env sets, each with its variable. They cannot be changed here."""
    environment_error: ChoiceError | None
    options: list[ConnectionOption]


class TestResult(BaseModel):
    error: ModelErrorCode | None


def _option(type: ConnectionType, request: Request) -> ConnectionOption:
    key = key_for(type, request.app.state.settings)
    return ConnectionOption(
        type=type,
        key_variable=key.variable if key else None,
        key_required=key is not None and key.required,
        key_set=key is not None and key.value is not None,
    )


def _check(models: ModelService, connection: Connection) -> None:
    if not models.is_allowed(connection):
        raise HTTPException(409, "This is set in the environment. Change it in .env.")
    if not models.is_offered(connection.type):
        raise HTTPException(409, "The test model is switched off. Set JIMI_TEST_MODEL=true.")


@router.get("")
async def get_model(request: Request) -> ModelSettings:
    models: ModelService = request.app.state.models
    options = [_option(type, request) for type in ConnectionType if models.is_offered(type)]
    return ModelSettings(
        connection=await models.get_choice(),
        environment=models.environment.locked,
        environment_error=models.environment.error,
        options=options,
    )


@router.put("")
async def put_model(connection: Connection, request: Request) -> ModelSettings:
    models: ModelService = request.app.state.models
    _check(models, connection)
    await models.set_connection(connection)
    return await get_model(request)


@router.post("/test")
async def test_model(connection: Connection, request: Request) -> TestResult:
    """Send one small request with these values, without saving them."""
    models: ModelService = request.app.state.models
    _check(models, connection)
    message = ModelMessage(role="user", content="Reply with the single word OK.")
    call = ModelRequest(messages=(message,))
    error: ModelErrorCode | None = None
    async for event in models.stream("core", connection, call, CancellationToken()):
        if isinstance(event, ModelFailed):
            error = event.code
    return TestResult(error=error)
