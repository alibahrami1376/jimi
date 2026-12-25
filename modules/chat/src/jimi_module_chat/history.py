"""Decides which messages go out, and later shows which ones did.

Both use ``to_model``, so what is shown cannot differ from what was sent.
"""

from collections.abc import Iterable, Sequence
from enum import StrEnum

from jimi_sdk import ModelMessage, RequestDetails, RunReader
from pydantic import BaseModel

from jimi_module_chat.store import Message, SentRecord


def choose(earlier: Iterable[Message]) -> list[Message]:
    """The messages to send. A stopped or failed reply goes too, with the text it has."""
    return [message for message in earlier if message.text]


def to_model(system_prompt: str | None, messages: Iterable[Message]) -> tuple[ModelMessage, ...]:
    system = [ModelMessage(role="system", content=system_prompt)] if system_prompt else []
    return (*system, *(ModelMessage(role=old.role, content=old.text) for old in messages))


class LeftOutReason(StrEnum):
    NO_TEXT = "no_text"


class LeftOut(BaseModel):
    id: int
    reason: LeftOutReason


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
        sent = choose(earlier)
    else:
        ids = set(record.ids)
        sent = [message for message in earlier if message.id in ids]
    gone = {message.id for message in sent}
    run = await runs.get(reply.run_id) if reply.run_id else None
    return SentView(
        recorded=record.ids is not None,
        system_prompt=record.system_prompt,
        sent=[message.id for message in sent],
        left_out=[
            LeftOut(id=message.id, reason=LeftOutReason.NO_TEXT)
            for message in earlier
            if message.id not in gone
        ],
        request=runs.describe_request(run, to_model(record.system_prompt, sent)) if run else None,
    )
