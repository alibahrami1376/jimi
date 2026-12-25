"""Records what really went out to a provider, and explains it.

The body is read where the HTTP client is about to send it, so that everything a library adds by
itself is in it. Its text is never kept here: see ``record``.
"""

import logging
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextvars import ContextVar
from typing import NamedTuple

import httpx2
from jimi_sdk import (
    GenerationOptions,
    ModelMessage,
    OptionName,
    RequestDetails,
    RequestField,
    RunRequest,
)
from pydantic import JsonValue, TypeAdapter, ValidationError

from jimi_core.connections import Connection
from jimi_core.options import chosen

logger = logging.getLogger(__name__)

type Body = dict[str, JsonValue]


class Sent(NamedTuple):
    path: str
    content: bytes


class NotSentError(Exception):
    """Stops a request before it leaves."""


class Watch:
    """Collects what one call sends, and lets nothing through that is not as it was asked for."""

    def __init__(self, options: GenerationOptions, *, offline: bool = False) -> None:
        self.sent: list[Sent] = []
        self.lost: tuple[OptionName, ...] = ()
        """Options that are missing or different in the body, because the library dropped them."""
        self._options = options
        self._offline = offline
        _watch.set(self)

    def see(self, sent: Sent) -> None:
        self.lost = _lost(sent, self._options)
        if self.lost:
            raise NotSentError("The library did not pass on every option.")
        self.sent.append(sent)
        if self._offline:
            raise NotSentError("This was only a preview.")


# The call that is being made in this context. Clients may be shared between calls.
_watch: ContextVar[Watch | None] = ContextVar("watch", default=None)


async def on_request(request: httpx2.Request) -> None:
    """Give this to ``build_model``. The HTTP client calls it with each finished request."""
    watch = _watch.get()
    if watch is not None:
        # Only the path: a query or a header could hold a key.
        watch.see(Sent(request.url.path, request.content))


# Everything that can hold text of a conversation, in any of the formats below.
TEXT_FIELDS = {"messages", "system", "contents", "systemInstruction", "input", "instructions"}


def _chat_completions(messages: Sequence[ModelMessage]) -> Body:
    return {"messages": [{"role": m.role, "content": m.content} for m in messages]}


def _responses(messages: Sequence[ModelMessage]) -> Body:
    def content(message: ModelMessage) -> JsonValue:
        if message.role != "assistant":
            return message.content
        return [{"type": "output_text", "text": message.content, "annotations": []}]

    return {"input": [{"type": "message", "role": m.role, "content": content(m)} for m in messages]}


def _anthropic(messages: Sequence[ModelMessage]) -> Body:
    turns: list[tuple[str, list[str]]] = []
    for message in messages:
        if message.role == "user" and turns and turns[-1][0] == "user":
            turns[-1][1].append(message.content)  # the library joins these into one
        elif message.role != "system":
            turns.append((message.role, [message.content]))
    body: Body = {
        "messages": [
            {
                "role": role,
                "content": texts[0]
                if len(texts) == 1
                else [{"type": "text", "text": text} for text in texts],
            }
            for role, texts in turns
        ]
    }
    if system := [m.content for m in messages if m.role == "system"]:
        body["system"] = system[0]
    return body


def _google(messages: Sequence[ModelMessage]) -> Body:
    roles = {"user": "user", "assistant": "model"}
    body: Body = {
        "contents": [
            {"parts": [{"text": m.content}], "role": roles[m.role]}
            for m in messages
            if m.role != "system"
        ]
    }
    if system := [m.content for m in messages if m.role == "system"]:
        body["systemInstruction"] = {"parts": [{"text": system[0]}]}
    return body


class Format(NamedTuple):
    end_of_path: str
    text: Callable[[Sequence[ModelMessage]], Body]
    """Puts the messages the way this format has them."""
    system: str
    names: dict[str, str]
    """The provider's names, by meaning."""


FORMATS = [
    Format(
        "/chat/completions",
        _chat_completions,
        'messages (role "system")',
        {
            "temperature": "temperature",
            "top_p": "top_p",
            "max_tokens": "max_completion_tokens",
            "stop": "stop",
            "tools": "tools",
        },
    ),
    Format(
        "/responses",
        _responses,
        "instructions",
        {
            "temperature": "temperature",
            "top_p": "top_p",
            "max_tokens": "max_output_tokens",
            "tools": "tools",
        },
    ),
    Format(
        "/messages",
        _anthropic,
        "system",
        {
            "temperature": "temperature",
            "top_p": "top_p",
            "max_tokens": "max_tokens",
            "stop": "stop_sequences",
            "tools": "tools",
        },
    ),
    Format(
        ":streamGenerateContent",
        _google,
        "systemInstruction",
        {
            "temperature": "generationConfig.temperature",
            "top_p": "generationConfig.topP",
            "max_tokens": "generationConfig.maxOutputTokens",
            "stop": "generationConfig.stopSequences",
            "tools": "tools",
        },
    ),
]

OTHER_MEANINGS = {
    "model": "model",
    "stream": "stream",
    "stream_options.include_usage": "include_usage",
    "store": "store",
    "safetySettings": "safety",
    "generationConfig.candidateCount": "candidates",
}


def _format(path: str) -> Format | None:
    return next((format for format in FORMATS if path.endswith(format.end_of_path)), None)


def _read(content: bytes) -> Body | None:
    try:
        return TypeAdapter[Body](Body).validate_json(content)
    except ValidationError:
        return None


def _lost(sent: Sent, options: GenerationOptions) -> tuple[OptionName, ...]:
    format = _format(sent.path)
    body = _read(sent.content)
    if format is None or body is None:
        return ()
    there = dict(_flatten(body))
    return tuple(
        name
        for name, value in chosen(options).items()
        if there.get(format.names.get(name, "")) != value
    )


def record(
    sent: Sequence[Sent], connection: Connection, messages: Sequence[ModelMessage]
) -> RunRequest | None:
    """What may be stored: the fields of the body that hold no text of the conversation."""
    if not sent:
        return None
    path, content = sent[-1]
    format = _format(path)
    body = _read(content)
    if format is None or body is None:
        # Without knowing the format, nobody can say which of its fields hold text.
        logger.error("A request of type %s has an unknown format", connection.type)
        return None
    fields = {name: value for name, value in body.items() if name not in TEXT_FIELDS}
    can_rebuild = fields | format.text(messages) == body
    if not can_rebuild:
        logger.warning("A request of type %s cannot be rebuilt exactly", connection.type)
    return RunRequest(path=path, fields=fields, can_rebuild=can_rebuild)


def _flatten(fields: Mapping[str, JsonValue], start: str = "") -> Iterator[tuple[str, JsonValue]]:
    for name, value in fields.items():
        if isinstance(value, dict) and value:
            yield from _flatten(value, f"{start}{name}.")
        else:
            yield start + name, value


def describe(request: RunRequest | None, messages: Sequence[ModelMessage]) -> RequestDetails | None:
    format = _format(request.path) if request else None
    if request is None or format is None:
        return None
    meanings = OTHER_MEANINGS | {name: meaning for meaning, name in format.names.items()}
    fields = [
        RequestField(name=name, meaning=meanings.get(name), value=value)
        for name, value in _flatten(request.fields)
    ]
    order = list(meanings)
    fields.sort(key=lambda f: order.index(f.name) if f.name in order else len(order))
    there = {field.name for field in fields}
    not_sent = [
        RequestField(name=name, meaning=meaning)
        for meaning, name in format.names.items()
        if name not in there
    ]
    if not any(message.role == "system" for message in messages):
        not_sent.insert(0, RequestField(name=format.system, meaning="system"))
    body = request.fields | format.text(messages) if request.can_rebuild else None
    return RequestDetails(path=request.path, fields=fields, not_sent=not_sent, body=body)
