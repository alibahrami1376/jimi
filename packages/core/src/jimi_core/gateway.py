"""The one place that calls a model. Modules reach it through ``jimi_sdk.ModelGateway``."""

import asyncio
import logging
import time
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import aclosing
from typing import cast

from jimi_sdk import (
    CancellationToken,
    ModelCancelled,
    ModelCompleted,
    ModelDelta,
    ModelErrorCode,
    ModelEvent,
    ModelFailed,
    ModelRequest,
    ModelState,
    RequestPreview,
    RunStatus,
)
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    BaseMessage,
    HumanMessage,
    SystemMessage,
)
from langchain_core.messages.ai import UsageMetadata, add_usage
from langsmith.run_helpers import (
    tracing_context,  # pyright: ignore[reportUnknownVariableType]
)
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine

from jimi_core import tables
from jimi_core.config import Settings
from jimi_core.connections import Connection, ConnectionType, build_model, key_for
from jimi_core.database import DatabaseUnavailableError, core_transaction
from jimi_core.model_choice import ModelChoice, combine, read_environment
from jimi_core.model_errors import classify, error_text, failed, http_status
from jimi_core.options import RULES, arguments, beyond_limits, named_in
from jimi_core.requests import Watch, describe, on_request, record
from jimi_core.runs import RunRecorder

logger = logging.getLogger(__name__)

# The longest silence, before the first piece of the answer or between two pieces. Models that
# think first can be silent for a long time.
SILENCE_SECONDS = 180

MESSAGE_TYPES = {"system": SystemMessage, "user": HumanMessage, "assistant": AIMessage}

# Providers have different words for the two reasons that matter.
FINISH_REASONS = {"end_turn": "stop", "stop_sequence": "stop", "max_tokens": "length"}


def _finish_reason(chunk: AIMessageChunk) -> str | None:
    metadata = cast("dict[str, object]", chunk.response_metadata)
    reason = metadata.get("finish_reason") or metadata.get("stop_reason")
    if not reason:
        return None
    word = str(getattr(reason, "name", reason)).lower()
    return FINISH_REASONS.get(word, word)


def _input_tokens(usage: UsageMetadata | None) -> int | None:
    # A library may write 0 where the provider said nothing. No real request has 0 tokens.
    return (usage["input_tokens"] or None) if usage else None


def _stream(
    model: BaseChatModel, type: ConnectionType, request: ModelRequest
) -> AsyncGenerator[AIMessageChunk]:
    messages: list[BaseMessage] = [MESSAGE_TYPES[m.role](m.content) for m in request.messages]
    # Given with the call and not to the model, where some libraries drop values without a word.
    options = arguments(type, request.options)
    return cast("AsyncGenerator[AIMessageChunk]", model.astream(messages, **options))


async def _receive(
    model: BaseChatModel,
    type: ConnectionType,
    request: ModelRequest,
    cancellation: CancellationToken,
    *,
    tracing: bool,
) -> AsyncGenerator[AIMessageChunk | None]:
    """Yield the model's chunks. ``None`` means the caller asked to stop."""
    done = object()
    queue: asyncio.Queue[object] = asyncio.Queue()

    async def call() -> None:
        try:
            # Passed explicitly, so a LANGSMITH_* variable set for another project cannot turn
            # tracing on here.
            with tracing_context(enabled=tracing):
                chunks = _stream(model, type, request)
                async with aclosing(chunks):
                    async for chunk in chunks:
                        queue.put_nowait(chunk)
            queue.put_nowait(done)
        except Exception as error:
            queue.put_nowait(error)

    async def wait_for_stop() -> None:
        await cancellation.wait()
        queue.put_nowait(None)

    tasks = [asyncio.create_task(call()), asyncio.create_task(wait_for_stop())]
    try:
        while True:
            async with asyncio.timeout(SILENCE_SECONDS):
                item = await queue.get()
            if item is done:
                return
            if isinstance(item, Exception):
                raise item
            yield cast("AIMessageChunk | None", item)
            if item is None:
                return
    finally:
        for task in tasks:
            task.cancel()  # closes the connection to the provider


class ModelService:
    def __init__(self, engine: AsyncEngine, settings: Settings) -> None:
        self._engine = engine
        self._settings = settings
        self.runs = RunRecorder(engine)
        self.environment = read_environment(settings)

    async def _get_saved(self) -> ModelChoice:
        query = select(tables.settings.c.value).where(tables.settings.c.key == "model")
        async with core_transaction(self._engine) as database:
            value = await database.scalar(query)
        try:
            return ModelChoice.model_validate(value or {})
        except ValidationError:
            logger.error("The stored model connection is not valid")
            return ModelChoice()

    async def get_choice(self) -> ModelChoice:
        """What is used now: the environment first, then Settings."""
        if self.environment.error:
            return ModelChoice()
        return combine(self.environment.choice, await self._get_saved())

    async def get_connection(self) -> Connection | None:
        return (await self.get_choice()).connection()

    def is_allowed(self, connection: Connection) -> bool:
        """Whether these values leave alone everything that the environment sets."""
        chosen = self.environment.choice
        return not self.environment.error and all(
            getattr(chosen, field) == getattr(connection, field)
            for field in self.environment.locked
        )

    async def set_connection(self, connection: Connection) -> None:
        # A field from the environment keeps its saved value, which is back in use once the
        # line in .env is cleared.
        keep = set(self.environment.locked)
        if "type" in keep and connection.type is not ConnectionType.OPENAI_COMPATIBLE:
            keep.add("address")
        saved = (await self._get_saved()).model_dump(mode="json")
        new = connection.model_dump(mode="json")
        value = {field: (saved if field in keep else new)[field] for field in new}
        async with core_transaction(self._engine) as database:
            await database.execute(
                insert(tables.settings)
                .values(key="model", value=value)
                .on_conflict_do_update(index_elements=["key"], set_={"value": value})
            )

    def is_offered(self, type: ConnectionType) -> bool:
        return type is not ConnectionType.TEST or self._settings.jimi_test_model

    def problem(self, connection: Connection | None) -> ModelErrorCode | None:
        if connection is None or not self.is_offered(connection.type):
            return ModelErrorCode.NOT_CONFIGURED
        key = key_for(connection.type, self._settings)
        if key and key.required and not key.value:
            return ModelErrorCode.MISSING_KEY
        return None

    def _explain(
        self, error: Exception, connection: Connection, request: ModelRequest, watch: Watch
    ) -> ModelFailed:
        if watch.lost:
            return failed(ModelErrorCode.OPTION_NOT_ACCEPTED, watch.lost)
        code = classify(error)
        # A library may also refuse an option by itself, before anything is sent.
        if code is ModelErrorCode.REJECTED or not watch.sent:
            named = named_in(error_text(error), request.options)
            if named:
                return failed(ModelErrorCode.OPTION_NOT_ACCEPTED, named)
        only_openai_key = (
            connection.type is ConnectionType.OPENAI_COMPATIBLE
            and not self._settings.openai_compatible_api_key
            and self._settings.openai_api_key
        )
        if code is ModelErrorCode.WRONG_KEY and only_openai_key:
            return failed(ModelErrorCode.OPENAI_KEY_NOT_USED)
        return failed(code)

    async def preview(self, connection: Connection | None, request: ModelRequest) -> RequestPreview:
        if connection is None or connection.type is ConnectionType.TEST:
            return RequestPreview()
        refused = beyond_limits(connection.type, request.options)
        if refused:
            return RequestPreview(problem=failed(ModelErrorCode.OPTION_NOT_ACCEPTED, refused))
        watch = Watch(request.options, offline=True)
        try:
            model = await asyncio.to_thread(build_model, connection, None, on_request, offline=True)
            with tracing_context(enabled=False):
                async with aclosing(_stream(model, connection.type, request)) as chunks:
                    async for _ in chunks:
                        break
        except Exception as error:
            if not watch.sent:
                problem = self._explain(error, connection, request, watch)
                return RequestPreview(problem=problem)
        asked = record(watch.sent, connection, request.messages)
        return RequestPreview(details=describe(asked, request.messages))

    async def stream(
        self,
        module_id: str,
        connection: Connection | None,
        request: ModelRequest,
        cancellation: CancellationToken,
    ) -> AsyncGenerator[ModelEvent]:
        problem = self.problem(connection)
        if connection is None or problem:
            yield failed(problem or ModelErrorCode.NOT_CONFIGURED)
            return
        refused = beyond_limits(connection.type, request.options)
        if refused:
            yield failed(ModelErrorCode.OPTION_NOT_ACCEPTED, refused)
            return
        try:
            await self.runs.start(request.run_id, module_id, connection)
        except DatabaseUnavailableError:
            yield failed(ModelErrorCode.INTERNAL)  # no record, no call
            return

        started = time.monotonic()
        first_chunk_ms: int | None = None
        usage: UsageMetadata | None = None
        finish_reason: str | None = None

        def elapsed_ms() -> int:
            return round((time.monotonic() - started) * 1000)

        # What the run becomes if the caller walks away in the middle.
        end: ModelCompleted | ModelFailed | ModelCancelled = ModelCancelled()
        watch = Watch(request.options)
        try:
            key = key_for(connection.type, self._settings)
            secret = key.value if key else None
            model = await asyncio.to_thread(build_model, connection, secret, on_request)
            started = time.monotonic()  # loading a library is not the provider's time
            tracing = self._settings.jimi_langsmith_tracing
            stopped = False
            async with aclosing(
                _receive(model, connection.type, request, cancellation, tracing=tracing)
            ) as chunks:
                async for chunk in chunks:
                    if chunk is None:
                        stopped = True
                        break
                    if chunk.usage_metadata:
                        usage = add_usage(usage, chunk.usage_metadata)
                    finish_reason = _finish_reason(chunk) or finish_reason
                    if text := str(chunk.text):
                        if first_chunk_ms is None:
                            first_chunk_ms = elapsed_ms()
                        yield ModelDelta(text=text)
            if not stopped:
                end = ModelCompleted(
                    finish_reason=finish_reason,
                    input_tokens=_input_tokens(usage),
                    output_tokens=usage["output_tokens"] if usage else None,
                )
        except Exception as error:
            end = self._explain(error, connection, request, watch)
            # The error's text may quote the key or the conversation, so it is left out.
            logger.warning(
                "Run %s failed: %s (%s, status %s)",
                request.run_id,
                end.code,
                type(error).__name__,
                http_status(error),
            )
        finally:
            asked = record(watch.sent, connection, request.messages)
            # Shielded: the record must be closed even while the caller is being cancelled.
            await asyncio.shield(
                self.runs.finish(
                    request.run_id,
                    RunStatus(end.type),
                    error=end.code if isinstance(end, ModelFailed) else None,
                    duration_ms=elapsed_ms(),
                    first_chunk_ms=first_chunk_ms,
                    input_tokens=_input_tokens(usage),
                    output_tokens=usage["output_tokens"] if usage else None,
                    finish_reason=finish_reason,
                    request=asked.model_dump() if asked else None,
                )
            )
        yield end


class ModuleModels:
    """Implements ``jimi_sdk.ModelGateway`` for one module."""

    def __init__(self, service: ModelService, module_id: str) -> None:
        self._service = service
        self._module_id = module_id

    async def state(self) -> ModelState:
        connection = await self._service.get_connection()
        problem = self._service.problem(connection)
        return ModelState.model_validate(
            {
                "model": connection.model if connection else None,
                "is_test": connection is not None and connection.type is ConnectionType.TEST,
                "problem": problem,
                "options": RULES[connection.type] if connection else (),
            }
        )

    async def preview(self, request: ModelRequest) -> RequestPreview:
        return await self._service.preview(await self._service.get_connection(), request)

    async def stream(
        self, request: ModelRequest, *, cancellation: CancellationToken
    ) -> AsyncIterator[ModelEvent]:
        try:
            connection = await self._service.get_connection()
        except DatabaseUnavailableError:
            yield failed(ModelErrorCode.INTERNAL)
            return
        events = self._service.stream(self._module_id, connection, request, cancellation)
        async with aclosing(events):
            async for event in events:
                yield event
