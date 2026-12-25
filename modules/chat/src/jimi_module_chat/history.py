"""Decides which messages go out, and later shows which ones did.

Both use ``to_model``, so what is shown cannot differ from what was sent.
"""

from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from enum import StrEnum

from jimi_sdk import (
    ModelErrorCode,
    ModelGateway,
    ModelMessage,
    ModelRequest,
    OptionName,
    RequestDetails,
    RunReader,
)
from pydantic import BaseModel

from jimi_module_chat.settings import ChatSettings
from jimi_module_chat.store import Message, MessageState, SentRecord


def _with_text(earlier: Iterable[Message]) -> list[Message]:
    """A stopped or failed reply counts too, with the text it has."""
    return [message for message in earlier if message.text]


def choose(earlier: Iterable[Message], limit: int | None) -> list[Message]:
    """The messages to send, of which the last one is new."""
    chosen = _with_text(earlier)
    if limit is not None:
        chosen = chosen[-limit:]
    # Some providers refuse a conversation that starts with a reply.
    while chosen and chosen[0].role == "assistant":
        del chosen[0]
    return chosen


def to_model(system_prompt: str | None, messages: Iterable[Message]) -> tuple[ModelMessage, ...]:
    system = [ModelMessage(role="system", content=system_prompt)] if system_prompt else []
    return (*system, *(ModelMessage(role=old.role, content=old.text) for old in messages))


class LeftOutReason(StrEnum):
    NO_TEXT = "no_text"
    LIMIT = "limit"
    STARTS_WITH_REPLY = "starts_with_reply"
    """The limit let it through, but the first message must be the user's."""


class LeftOut(BaseModel):
    id: int
    reason: LeftOutReason


def _left_out(
    earlier: Sequence[Message], sent: Iterable[Message], limit: int | None
) -> list[LeftOut]:
    there = {message.id for message in sent}
    with_text = _with_text(earlier)
    within = {message.id for message in (with_text[-limit:] if limit else with_text)}

    def reason(message: Message) -> LeftOutReason:
        if not message.text:
            return LeftOutReason.NO_TEXT
        if message.id in within:
            return LeftOutReason.STARTS_WITH_REPLY
        return LeftOutReason.LIMIT

    return [
        LeftOut(id=message.id, reason=reason(message))
        for message in earlier
        if message.id not in there
    ]


class SentView(BaseModel):
    """What went out to get one reply. The page already has the messages, so it gets their ids."""

    recorded: bool
    """False for a reply from before this was recorded. The ids then follow today's rule."""
    system_prompt: str | None
    sent: list[int]
    left_out: list[LeftOut]
    request: RequestDetails | None


async def view(
    runs: RunReader, reply: Message, earlier: Sequence[Message], record: SentRecord
) -> SentView:
    if record.ids is None:
        sent = choose(earlier, None)
    else:
        ids = set(record.ids)
        sent = [message for message in earlier if message.id in ids]
    run = await runs.get(reply.run_id) if reply.run_id else None
    return SentView(
        recorded=record.ids is not None,
        system_prompt=record.system_prompt,
        sent=[message.id for message in sent],
        left_out=_left_out(earlier, sent, record.history_limit),
        request=runs.describe_request(run, to_model(record.system_prompt, sent)) if run else None,
    )


class NextRequest(BaseModel):
    """What the next message would send, with these settings."""

    sent: list[int]
    """The earlier messages. The new one follows them."""
    left_out: list[LeftOut]
    request: RequestDetails | None
    problem: ModelErrorCode | None
    refused_options: tuple[OptionName, ...]


async def preview(
    models: ModelGateway, earlier: Sequence[Message], settings: ChatSettings
) -> NextRequest:
    new = Message(
        id=0,
        role="user",
        text="…",
        state=MessageState.COMPLETE,
        error=None,
        cut_short=False,
        run_id=None,
        created_at=datetime.now(UTC),
    )
    everything = [*earlier, new]
    sent = choose(everything, settings.history_limit)
    messages = to_model(settings.system_prompt, sent)
    result = await models.preview(ModelRequest(messages=messages, options=settings.options))
    details = result.details
    return NextRequest(
        sent=[message.id for message in sent if message is not new],
        left_out=_left_out(everything, sent, settings.history_limit),
        # Without the body, which has a stand-in for the new message.
        request=details.model_copy(update={"body": None}) if details else None,
        problem=result.problem.code if result.problem else None,
        refused_options=result.problem.options if result.problem else (),
    )
