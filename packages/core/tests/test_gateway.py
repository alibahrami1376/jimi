import asyncio
import logging
import socket
from collections.abc import AsyncGenerator, AsyncIterator, Iterator
from contextlib import aclosing
from typing import cast
from uuid import uuid4

import pytest
import pytest_asyncio
from database_guard import make_settings
from fake_provider import SECRET_TEXT, Provider, fake_provider
from jimi_core import gateway
from jimi_core.connections import ADDRESSES, Connection, ConnectionType
from jimi_core.database import create_engine
from jimi_core.gateway import ModelService, ModuleModels
from jimi_core.requests import Sent, record
from jimi_core.runs import ModuleRuns
from jimi_sdk import (
    CancellationToken,
    GenerationOptions,
    ModelCancelled,
    ModelCompleted,
    ModelDelta,
    ModelErrorCode,
    ModelEvent,
    ModelFailed,
    ModelMessage,
    ModelRequest,
    Run,
    RunStatus,
)
from langchain_core.tracers import langchain as langchain_tracer
from pydantic import SecretStr, ValidationError
from sqlalchemy import URL

KEYS = {
    ConnectionType.OPENAI: "sk-openai-secret",
    ConnectionType.OPENAI_COMPATIBLE: "sk-compatible-secret",
    ConnectionType.ANTHROPIC: "sk-anthropic-secret",
    ConnectionType.GOOGLE: "sk-google-secret",
}
REAL_TYPES = list(KEYS)


@pytest.fixture
def provider(monkeypatch: pytest.MonkeyPatch) -> Iterator[Provider]:
    with fake_provider() as running:
        monkeypatch.setitem(ADDRESSES, ConnectionType.OPENAI, f"{running.address}/v1")
        monkeypatch.setitem(ADDRESSES, ConnectionType.ANTHROPIC, running.address)
        monkeypatch.setitem(ADDRESSES, ConnectionType.GOOGLE, running.address)
        yield running


@pytest_asyncio.fixture
async def service(migrated_url: URL) -> AsyncIterator[ModelService]:
    engine = create_engine(migrated_url)
    keys = {f"{type.value}_api_key": SecretStr(key) for type, key in KEYS.items()}
    yield ModelService(engine, make_settings(migrated_url, jimi_test_model=True, **keys))
    await engine.dispose()


def connect(type: ConnectionType, model: str, provider: Provider) -> Connection:
    custom = type is ConnectionType.OPENAI_COMPATIBLE
    return Connection(type=type, model=model, address=f"{provider.address}/v1" if custom else None)


def ask(text: str = "private words") -> ModelRequest:
    return ModelRequest(
        messages=(
            ModelMessage(role="system", content="Be brief."),
            ModelMessage(role="user", content=text),
        )
    )


async def collect(
    service: ModelService, connection: Connection | None, token: CancellationToken | None = None
) -> tuple[list[ModelEvent], Run | None]:
    request = ask()
    events = [
        event
        async for event in service.stream("demo", connection, request, token or CancellationToken())
    ]
    runs = ModuleRuns(service._engine, "demo")  # pyright: ignore[reportPrivateUsage]
    return events, await runs.get(request.run_id)


@pytest.mark.parametrize("type", REAL_TYPES)
async def test_each_provider_streams_with_its_own_key(
    service: ModelService, provider: Provider, type: ConnectionType
) -> None:
    connection = connect(type, "good", provider)
    events, run = await collect(service, connection)

    assert "".join(event.text for event in events if isinstance(event, ModelDelta)) == "Hello"
    assert events[-1] == ModelCompleted(finish_reason="stop", input_tokens=7, output_tokens=2)
    assert [event.type for event in events].count("completed") == 1

    [(path, headers, body)] = provider.requests
    sent = f"{path} {headers} {body}"
    assert KEYS[type] in str(headers)
    assert KEYS[type] not in path
    assert not [key for other, key in KEYS.items() if other is not type and key in sent]
    assert "private words" in str(body)

    assert run
    assert run.status is RunStatus.COMPLETED
    assert (run.connection, run.model, run.address) == (type, "good", connection.address)
    assert (run.input_tokens, run.output_tokens, run.finish_reason) == (7, 2, "stop")
    assert run.duration_ms is not None
    assert run.first_chunk_ms is not None
    for text in ("private words", "Be brief.", KEYS[type]):
        assert text not in run.model_dump_json()

    # What is shown is exactly what the provider received.
    details = ModuleRuns(service._engine, "demo").describe_request(run, ask().messages)  # pyright: ignore[reportPrivateUsage]
    assert details
    assert details.body == body
    assert details.path == path.split("?")[0]
    assert "system" not in {field.meaning for field in details.not_sent}
    assert None not in {field.meaning for field in details.fields}


AWKWARD = (
    ModelMessage(role="user", content="one"),
    ModelMessage(role="user", content=" two\n"),
    ModelMessage(role="assistant", content="three "),
    ModelMessage(role="assistant", content="چهار"),
    ModelMessage(role="user", content="five"),
)


@pytest.mark.parametrize("model", ["good", "codex-any"])
@pytest.mark.parametrize("type", REAL_TYPES)
async def test_awkward_history_is_shown_as_it_was_sent(
    service: ModelService, provider: Provider, type: ConnectionType, model: str
) -> None:
    request = ModelRequest(messages=AWKWARD)
    async for _ in service.stream(
        "demo", connect(type, model, provider), request, CancellationToken()
    ):
        pass
    runs = ModuleRuns(service._engine, "demo")  # pyright: ignore[reportPrivateUsage]
    run = await runs.get(request.run_id)
    assert run
    details = runs.describe_request(run, AWKWARD)
    assert details
    assert details.body == provider.requests[0][2]
    assert details.not_sent[0].meaning == "system"
    assert not {field.name for field in details.fields} & {f.name for f in details.not_sent}


OPTIONS = GenerationOptions(temperature=0, top_p=0.5, max_tokens=50, stop=("END", "پایان"))
VALUES = {"temperature": 0, "top_p": 0.5, "max_tokens": 50, "stop": ["END", "پایان"]}


async def run_with(
    service: ModelService, connection: Connection, options: GenerationOptions
) -> tuple[ModelEvent, Run | None]:
    request = ModelRequest(messages=AWKWARD, options=options)
    events = [e async for e in service.stream("demo", connection, request, CancellationToken())]
    runs = ModuleRuns(service._engine, "demo")  # pyright: ignore[reportPrivateUsage]
    return events[-1], await runs.get(request.run_id)


# These names make the libraries add or drop values by themselves.
@pytest.mark.parametrize("model", ["good", "o1-any", "gpt-5"])
@pytest.mark.parametrize("type", REAL_TYPES)
async def test_options_are_sent_as_set_and_absent_when_empty(
    service: ModelService, provider: Provider, type: ConnectionType, model: str
) -> None:
    connection = connect(type, model, provider)
    for options, expected in [(GenerationOptions(), {}), (OPTIONS, VALUES)]:
        request = ModelRequest(messages=AWKWARD, options=options)
        preview = await service.preview(connection, request)
        assert provider.requests == []  # a preview sends nothing

        event, run = await run_with(service, connection, options)
        assert event.type == "completed"
        assert run
        details = ModuleRuns(service._engine, "demo").describe_request(run, AWKWARD)  # pyright: ignore[reportPrivateUsage]
        assert details
        assert details.body == provider.requests.pop()[2]
        assert preview.details == details

        sent = {field.meaning: field.value for field in details.fields}
        if type is ConnectionType.ANTHROPIC and not expected:
            assert sent.pop("max_tokens")  # Anthropic requires it
        assert {name: value for name, value in sent.items() if name in VALUES} == expected


@pytest.mark.parametrize("type", REAL_TYPES)
async def test_a_refused_option_is_named(
    service: ModelService, provider: Provider, type: ConnectionType
) -> None:
    connection = connect(type, "no-temperature", provider)
    event, run = await run_with(service, connection, OPTIONS)
    assert isinstance(event, ModelFailed)
    assert (event.code, event.options) == (ModelErrorCode.OPTION_NOT_ACCEPTED, ("temperature",))
    assert run
    assert run.error == ModelErrorCode.OPTION_NOT_ACCEPTED

    # Without the option the same answer is not about it.
    event, _ = await run_with(service, connection, GenerationOptions(max_tokens=5))
    assert isinstance(event, ModelFailed)
    assert (event.code, event.options) == (ModelErrorCode.REJECTED, ())


@pytest.mark.parametrize(
    ("type", "model", "options", "refused"),
    [
        # Beyond the documented limits.
        (ConnectionType.OPENAI, "good", GenerationOptions(temperature=2.1), "temperature"),
        (ConnectionType.ANTHROPIC, "good", GenerationOptions(temperature=1.1), "temperature"),
        (ConnectionType.GOOGLE, "good", GenerationOptions(stop=tuple("abcdef")), "stop"),
        # The library drops it without a word, or refuses it by itself.
        (ConnectionType.OPENAI, "codex-any", GenerationOptions(stop=("END",)), "stop"),
        (ConnectionType.ANTHROPIC, "claude-opus-5-6", GenerationOptions(top_p=0.5), "top_p"),
        (ConnectionType.ANTHROPIC, "claude-opus-5-6", GenerationOptions(top_p=1), "top_p"),
    ],
)
async def test_no_option_is_dropped_in_silence(
    service: ModelService,
    provider: Provider,
    type: ConnectionType,
    model: str,
    options: GenerationOptions,
    refused: str,
) -> None:
    connection = connect(type, model, provider)
    event, _ = await run_with(service, connection, options)
    assert isinstance(event, ModelFailed)
    assert (event.code, event.options) == (ModelErrorCode.OPTION_NOT_ACCEPTED, (refused,))
    preview = await service.preview(connection, ModelRequest(messages=AWKWARD, options=options))
    assert preview.problem == event
    assert provider.requests == []


async def test_unknown_formats_are_not_recorded() -> None:
    connection = Connection(type=ConnectionType.OPENAI, model="any")
    body = b'{"model": "any", "prompt": "private words"}'
    assert record([Sent("/v1/other", body)], connection, AWKWARD) is None
    assert record([Sent("/v1/messages", b"private words")], connection, AWKWARD) is None
    changed = record([Sent("/v1/messages", b'{"messages": []}')], connection, AWKWARD)
    assert changed
    assert not changed.can_rebuild


@pytest.mark.parametrize("type", REAL_TYPES)
@pytest.mark.parametrize(
    ("model", "code"),
    [
        ("bad-key", ModelErrorCode.WRONG_KEY),
        ("no-such-model", ModelErrorCode.UNKNOWN_MODEL),
        ("too-many", ModelErrorCode.RATE_LIMITED),
        ("no-credit", ModelErrorCode.NO_CREDIT),
        ("too-long", ModelErrorCode.TOO_LONG),
        ("odd-request", ModelErrorCode.REJECTED),
        ("broken", ModelErrorCode.PROVIDER_ERROR),
        ("drops", ModelErrorCode.NETWORK),
    ],
)
async def test_provider_errors_are_clear_and_safe(
    service: ModelService,
    provider: Provider,
    caplog: pytest.LogCaptureFixture,
    type: ConnectionType,
    model: str,
    code: ModelErrorCode,
) -> None:
    caplog.set_level(logging.DEBUG, logger="jimi_core")
    events, run = await collect(service, connect(type, model, provider))
    last = events[-1]
    assert isinstance(last, ModelFailed)
    assert last.code is code
    assert len(provider.requests) == 1  # no hidden retries
    assert run
    assert (run.status, run.error) == (RunStatus.FAILED, code)
    for text in (last.message, caplog.text, run.model_dump_json()):
        assert KEYS[type] not in text
        assert SECRET_TEXT not in text
        assert "private words" not in text


async def test_unreachable_address(service: ModelService) -> None:
    with socket.socket() as unused:
        unused.bind(("127.0.0.1", 0))
        address = f"http://127.0.0.1:{unused.getsockname()[1]}/v1"
        connection = Connection(type=ConnectionType.OPENAI_COMPATIBLE, model="any", address=address)
        events, run = await collect(service, connection)
    assert [event.type for event in events] == ["failed"]
    assert run
    assert run.error == ModelErrorCode.NETWORK


async def test_silence_times_out(
    service: ModelService, provider: Provider, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gateway, "SILENCE_SECONDS", 0.3)
    events, run = await collect(service, connect(ConnectionType.OPENAI, "silent", provider))
    assert isinstance(events[-1], ModelFailed)
    assert events[-1].code is ModelErrorCode.TIMEOUT
    assert run
    assert run.status is RunStatus.FAILED
    assert await asyncio.to_thread(provider.hung_up.wait, 3)


@pytest.mark.parametrize("type", REAL_TYPES)
async def test_stop_closes_the_connection(
    service: ModelService, provider: Provider, type: ConnectionType
) -> None:
    token = CancellationToken()

    async def stop_once_sent() -> None:
        await asyncio.to_thread(provider.asked.wait, 30)  # loading a library can take a while
        await asyncio.sleep(0.2)
        token.cancel()

    stopping = asyncio.create_task(stop_once_sent())
    events, run = await collect(service, connect(type, "endless", provider), token)
    await stopping
    assert events[-1] == ModelCancelled()
    assert run
    assert run.status is RunStatus.CANCELLED
    assert run.request  # also known for a reply that was stopped
    assert await asyncio.to_thread(provider.hung_up.wait, 3)


async def test_leaving_the_stream_ends_the_run(service: ModelService) -> None:
    connection = Connection(type=ConnectionType.TEST, model="slow")
    await service.set_connection(connection)
    request = ask()
    stream = ModuleModels(service, "demo").stream(request, cancellation=CancellationToken())
    async with aclosing(cast("AsyncGenerator[ModelEvent]", stream)) as events:
        async for _ in events:
            break
    run = await ModuleRuns(service._engine, "demo").get(request.run_id)  # pyright: ignore[reportPrivateUsage]
    assert run
    assert run.status is RunStatus.CANCELLED


async def test_test_model_reports_no_tokens(service: ModelService) -> None:
    events, run = await collect(service, Connection(type=ConnectionType.TEST, model="normal"))
    assert events[-1] == ModelCompleted(finish_reason="stop")
    text = "".join(event.text for event in events if isinstance(event, ModelDelta))
    assert text.endswith("private words")
    assert run
    assert run.input_tokens is None
    assert run.request is None  # nothing left this computer

    events, _ = await collect(service, Connection(type=ConnectionType.TEST, model="error"))
    assert isinstance(events[-1], ModelFailed)
    assert events[-1].code is ModelErrorCode.NETWORK
    assert len(events) > 1


async def test_open_runs_become_interrupted_at_the_next_start(service: ModelService) -> None:
    engine = service._engine  # pyright: ignore[reportPrivateUsage]
    connection = Connection(type=ConnectionType.TEST, model="x")
    run_id = uuid4()
    await service.runs.start(run_id, "demo", connection)
    await service.runs.recover()  # the same process does not touch its own runs

    runs = ModuleRuns(engine, "demo")
    run = await runs.get(run_id)
    assert run
    assert run.status is RunStatus.RUNNING

    restarted = ModelService(engine, service._settings)  # pyright: ignore[reportPrivateUsage]
    await restarted.runs.recover()
    run = await runs.get(run_id)
    assert run
    assert run.status is RunStatus.INTERRUPTED
    assert await ModuleRuns(engine, "other").get(run_id) is None
    assert await ModuleRuns(engine, "other").get_many([run_id]) == {}
    assert await runs.get_many([run_id, uuid4()]) == {run_id: await runs.get(run_id)}
    assert await runs.get_many([]) == {}
    assert await ModuleRuns(engine, "other").list_recent() == []


async def test_nothing_is_sent_without_a_connection_or_key(
    migrated_url: URL, provider: Provider
) -> None:
    engine = create_engine(migrated_url)
    service = ModelService(engine, make_settings(migrated_url))
    try:
        for connection, code in [
            (None, ModelErrorCode.NOT_CONFIGURED),
            (connect(ConnectionType.OPENAI, "good", provider), ModelErrorCode.MISSING_KEY),
            (Connection(type=ConnectionType.TEST, model="x"), ModelErrorCode.NOT_CONFIGURED),
        ]:
            events, run = await collect(service, connection)
            assert [cast("ModelFailed", event).code for event in events] == [code]
            assert run is None

        # A local server works without any key, and another key is not borrowed for it.
        compatible = connect(ConnectionType.OPENAI_COMPATIBLE, "good", provider)
        events, _ = await collect(service, compatible)
        assert events[-1].type == "completed"
    finally:
        await engine.dispose()
    assert len(provider.requests) == 1


async def test_foreign_environment_is_ignored(
    service: ModelService, provider: Provider, monkeypatch: pytest.MonkeyPatch
) -> None:
    traced: list[object] = []

    class Tracer:
        def __init__(self, *args: object, **kwargs: object) -> None:
            traced.append(args)

    monkeypatch.setattr(langchain_tracer, "LangChainTracer", Tracer)
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.setenv("LANGCHAIN_TRACING_V2", "true")
    monkeypatch.setenv("LANGSMITH_API_KEY", "unused")
    for name in ("OPENAI_BASE_URL", "OPENAI_API_BASE", "ANTHROPIC_BASE_URL", "ANTHROPIC_API_URL"):
        monkeypatch.setenv(name, "http://127.0.0.1:1/elsewhere")
    monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", "http://127.0.0.1:1/elsewhere")
    monkeypatch.setenv("GOOGLE_GENAI_USE_VERTEXAI", "true")
    for type in REAL_TYPES:
        events, _ = await collect(service, connect(type, "good", provider))
        assert events[-1].type == "completed", type
    assert traced == []


@pytest.mark.parametrize(
    "values",
    [
        {"type": "openai", "model": "m", "address": "http://evil.example"},
        {"type": "openai", "model": "  "},
        {"type": "openai_compatible", "model": "m"},
        {"type": "openai_compatible", "model": "m", "address": "ftp://host"},
        {"type": "openai_compatible", "model": "m", "address": "http://user:pass@host"},
        {"type": "openai_compatible", "model": "m", "address": "http://host/?key=1"},
        {"type": "openai_compatible", "model": "m", "address": "http://[broken"},
    ],
)
def test_bad_connections_are_refused(values: dict[str, str]) -> None:
    with pytest.raises(ValidationError):
        Connection.model_validate(values)


async def test_openai_key_never_goes_to_an_address_from_the_environment(
    migrated_url: URL, provider: Provider
) -> None:
    engine = create_engine(migrated_url)
    settings = make_settings(
        migrated_url,
        openai_api_key=SecretStr(KEYS[ConnectionType.OPENAI]),
        openai_compatible_api_key=SecretStr(KEYS[ConnectionType.OPENAI_COMPATIBLE]),
        jimi_model_base_url=f"{provider.address}/v1",
        jimi_model_name="good",
    )
    service = ModelService(engine, settings)
    try:
        events, _ = await collect(service, await service.get_connection())
    finally:
        await engine.dispose()
    assert events[-1].type == "completed"
    [(_, headers, _)] = provider.requests
    assert KEYS[ConnectionType.OPENAI] not in str(headers)
    assert KEYS[ConnectionType.OPENAI_COMPATIBLE] in str(headers)


async def test_refused_custom_address_names_its_own_key(
    migrated_url: URL, provider: Provider
) -> None:
    engine = create_engine(migrated_url)
    openai_key = KEYS[ConnectionType.OPENAI]
    settings = make_settings(migrated_url, openai_api_key=SecretStr(openai_key))
    connection = connect(ConnectionType.OPENAI_COMPATIBLE, "bad-key", provider)
    try:
        events, _ = await collect(ModelService(engine, settings), connection)
    finally:
        await engine.dispose()
    assert isinstance(events[-1], ModelFailed)
    assert events[-1].code is ModelErrorCode.OPENAI_KEY_NOT_USED
    assert "OPENAI_COMPATIBLE_API_KEY" in events[-1].message
    assert openai_key not in str(provider.requests)
