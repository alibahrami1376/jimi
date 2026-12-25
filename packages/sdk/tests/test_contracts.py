"""Small fakes that show each contract can be implemented and used as documented."""

import asyncio
from collections.abc import AsyncIterator, Collection, Sequence
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from fastapi import APIRouter
from jimi_sdk import (
    CancellationToken,
    GenerationOptions,
    ModelCancelled,
    ModelCompleted,
    ModelDelta,
    ModelErrorCode,
    ModelEvent,
    ModelFailed,
    ModelGateway,
    ModelMessage,
    ModelRequest,
    ModelState,
    Module,
    ModuleContext,
    ModuleDatabase,
    ModuleManifest,
    RequestDetails,
    RequestPreview,
    Run,
    RunReader,
    RunStatus,
    SettingsStore,
)
from pydantic import JsonValue, TypeAdapter, ValidationError
from sqlalchemy.ext.asyncio import AsyncConnection

REQUEST = ModelRequest(messages=(ModelMessage(role="user", content="hi"),))


class FakeGateway:
    async def state(self) -> ModelState:
        return ModelState(model="fake", is_test=True)

    async def preview(self, request: ModelRequest) -> RequestPreview:
        return RequestPreview()

    async def stream(
        self, request: ModelRequest, *, cancellation: CancellationToken
    ) -> AsyncIterator[ModelEvent]:
        for text in ("a", "b"):
            if cancellation.is_cancelled:
                yield ModelCancelled()
                return
            yield ModelDelta(text=text)
        yield ModelCompleted()


class Runs:
    def __init__(self, *runs: Run) -> None:
        self.runs = list(runs)

    async def get(self, run_id: UUID) -> Run | None:
        return next((run for run in self.runs if run.id == run_id), None)

    async def get_many(self, run_ids: Collection[UUID]) -> dict[UUID, Run]:
        return {run.id: run for run in self.runs if run.id in run_ids}

    async def list_recent(self, *, limit: int = 50) -> list[Run]:
        return self.runs[:limit]

    def describe_request(self, run: Run, messages: Sequence[ModelMessage]) -> RequestDetails | None:
        return None


class Settings:
    def __init__(self) -> None:
        self.values: dict[str, JsonValue] = {}

    async def get(self, key: str) -> JsonValue:
        return self.values.get(key)

    async def set(self, key: str, value: JsonValue) -> None:
        self.values[key] = value

    async def delete(self, key: str) -> None:
        self.values.pop(key, None)


async def test_stream_completes() -> None:
    gateway: ModelGateway = FakeGateway()
    events = [e async for e in gateway.stream(REQUEST, cancellation=CancellationToken())]
    assert [e.type for e in events] == ["delta", "delta", "completed"]


async def test_stream_can_be_cancelled() -> None:
    gateway: ModelGateway = FakeGateway()
    token = CancellationToken()
    types: list[str] = []
    async for event in gateway.stream(REQUEST, cancellation=token):
        types.append(event.type)
        token.cancel()
    assert types == ["delta", "cancelled"]


async def test_token_wakes_waiters() -> None:
    token = CancellationToken()
    waiter = asyncio.create_task(token.wait())
    await asyncio.sleep(0)
    assert not waiter.done()
    token.cancel()
    token.cancel()
    await asyncio.wait_for(waiter, 1)


@pytest.mark.parametrize(
    "event",
    [
        ModelDelta(text="x"),
        ModelCompleted(finish_reason="length", input_tokens=3),
        ModelFailed(code=ModelErrorCode.TIMEOUT, message="Too slow"),
        ModelCancelled(),
    ],
)
def test_events_round_trip(event: ModelEvent) -> None:
    adapter: TypeAdapter[ModelEvent] = TypeAdapter(ModelEvent)
    assert adapter.validate_json(adapter.dump_json(event)) == event


def test_request_needs_a_message() -> None:
    with pytest.raises(ValidationError):
        ModelRequest(messages=())


def test_module_registers() -> None:
    class Database:
        def transaction(self) -> AbstractAsyncContextManager[AsyncConnection]:
            raise NotImplementedError

    class Context:
        def __init__(self) -> None:
            self.database: ModuleDatabase = Database()
            self.models: ModelGateway = FakeGateway()
            self.runs: RunReader = Runs()
            self.settings: SettingsStore = Settings()
            self.routers: list[APIRouter] = []
            self.schemas: list[str] = []

        def add_router(self, router: APIRouter) -> None:
            self.routers.append(router)

        def add_migrations(self, location: Path, *, schema: str) -> None:
            self.schemas.append(schema)

    class Example:
        manifest = ModuleManifest(id="example", name="Example", version="1", sdk_version=">=0.1")

        def register(self, context: ModuleContext) -> None:
            context.add_router(APIRouter())
            context.add_migrations(Path("migrations"), schema="example")

    context = Context()
    module: Module = Example()
    assert isinstance(module, Module)
    module.register(context)
    assert len(context.routers) == 1
    assert context.schemas == ["example"]


async def test_reader_and_settings() -> None:
    run = Run(
        id=uuid4(),
        connection="test",
        model="fake",
        status=RunStatus.RUNNING,
        started_at=datetime.now(UTC),
    )

    runs: RunReader = Runs(run)
    assert await runs.get(run.id) == run
    assert await runs.get(uuid4()) is None
    assert await runs.list_recent() == [run]
    assert await runs.get_many([run.id]) == {run.id: run}

    settings: SettingsStore = Settings()
    await settings.set("theme", {"dark": True})
    assert await settings.get("theme") == {"dark": True}
    await settings.delete("theme")
    await settings.delete("theme")
    assert await settings.get("theme") is None


@pytest.mark.parametrize(
    "values",
    [
        {"temperature": -1},
        {"temperature": float("nan")},
        {"top_p": 1.1},
        {"max_tokens": 0},
        {"stop": [""]},
        {"seed": 1},
    ],
)
def test_impossible_options_are_refused(values: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        GenerationOptions.model_validate(values)
