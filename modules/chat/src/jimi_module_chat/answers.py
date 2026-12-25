"""Replies that are being written right now, in this process."""

import asyncio
import logging
import time
from collections.abc import AsyncGenerator
from typing import Literal
from uuid import UUID, uuid4

from jimi_sdk import (
    CancellationToken,
    ModelCompleted,
    ModelDelta,
    ModelErrorCode,
    ModelFailed,
    ModelGateway,
    ModelRequest,
    RunReader,
)
from pydantic import BaseModel

from jimi_module_chat.history import choose, to_model
from jimi_module_chat.runs import attach_runs
from jimi_module_chat.settings import ChatSettings
from jimi_module_chat.store import Message, MessageState, SentRecord, Store

logger = logging.getLogger(__name__)

# How much text a crash can lose.
SAVE_SECONDS = 1

# Something is sent at least this often, because a closed page is noticed only when sending.
KEEP_ALIVE_SECONDS = 5


class Started(BaseModel):
    type: Literal["start"] = "start"
    message: Message
    reply: Message


class Delta(BaseModel):
    type: Literal["delta"] = "delta"
    text: str


class Ended(BaseModel):
    type: Literal["end"] = "end"
    reply: Message


type AnswerEvent = Started | Delta | Ended


class AlreadyAnsweringError(Exception):
    pass


class _Answer:
    def __init__(self) -> None:
        self.token = CancellationToken()
        self.events: asyncio.Queue[AnswerEvent] = asyncio.Queue()
        self.task: asyncio.Task[None] | None = None


class Answers:
    def __init__(self, store: Store, models: ModelGateway, runs: RunReader) -> None:
        self._store = store
        self._runs = runs
        self._models = models
        self._active: dict[UUID, _Answer] = {}

    def is_active(self, conversation_id: UUID) -> bool:
        return conversation_id in self._active

    async def start(self, conversation_id: UUID, text: str) -> AsyncGenerator[str] | None:
        """Save the message and start the reply. ``None`` if there is no such conversation.

        The reply is written by a task of its own, so that it is saved properly even when the
        page that asked for it is closed.
        """
        if conversation_id in self._active:
            raise AlreadyAnsweringError
        # Taken before the first await, so that two requests cannot both get here.
        answer = self._active[conversation_id] = _Answer()
        try:
            run_id = uuid4()
            saved = await self._store.add_exchange(conversation_id, text, run_id)
            if saved is None:
                del self._active[conversation_id]
                return None
            message, reply = saved
            history = await self._store.list_messages(conversation_id)
            settings = await self._store.get_settings(conversation_id) or ChatSettings()
            chosen = choose((m for m in history if m.id < reply.id), settings.history_limit)
            sent = SentRecord(
                [old.id for old in chosen], settings.system_prompt, settings.history_limit
            )
            await self._store.save_sent(reply.id, sent)
        except BaseException:
            self._active.pop(conversation_id, None)
            raise
        request = ModelRequest(
            run_id=run_id,
            messages=to_model(settings.system_prompt, chosen),
            options=settings.options,
        )
        answer.events.put_nowait(Started(message=message, reply=reply))
        answer.task = asyncio.create_task(self._write(conversation_id, answer, request, reply))
        return self._follow(answer)

    async def stop(self, conversation_id: UUID) -> None:
        """Stop the reply, if there is one, and wait until it is saved."""
        answer = self._active.get(conversation_id)
        if answer:
            answer.token.cancel()
            if answer.task:
                await asyncio.wait([answer.task])

    async def _write(
        self, conversation_id: UUID, answer: _Answer, request: ModelRequest, reply: Message
    ) -> None:
        saved_at = time.monotonic()
        # What the reply becomes if the server shuts down in the middle. A copy, because the
        # page is still to be told that the reply has only started.
        reply = reply.model_copy(update={"state": MessageState.STOPPED})
        try:
            async for event in self._models.stream(request, cancellation=answer.token):
                if isinstance(event, ModelDelta):
                    text = event.text.replace("\x00", "")  # PostgreSQL cannot store it
                    reply.text += text
                    answer.events.put_nowait(Delta(text=text))
                    if time.monotonic() - saved_at > SAVE_SECONDS:
                        unfinished = {"state": MessageState.ANSWERING}
                        await self._store.save_reply(reply.model_copy(update=unfinished))
                        saved_at = time.monotonic()
                elif isinstance(event, ModelCompleted):
                    reply.state = MessageState.COMPLETE
                    reply.cut_short = event.finish_reason == "length"
                elif isinstance(event, ModelFailed):
                    reply.state = MessageState.FAILED
                    reply.error = event.code
                    reply.refused_options = event.options or None
        except Exception as error:
            logger.error("Reply %d failed: %s", reply.id, type(error).__name__)
            reply.state = MessageState.FAILED
            reply.error = ModelErrorCode.INTERNAL
        finally:
            try:
                await asyncio.shield(self._store.save_reply(reply))
            except Exception as error:
                # Its row still says "answering", which is read as interrupted from now on.
                logger.error("Reply %d was not saved: %s", reply.id, type(error).__name__)
            del self._active[conversation_id]
            answer.events.put_nowait(Ended(reply=reply))

    async def _follow(self, answer: _Answer) -> AsyncGenerator[str]:
        """Yield the reply as server-sent events. Closing the page stops the reply."""
        try:
            while True:
                try:
                    async with asyncio.timeout(KEEP_ALIVE_SECONDS):
                        event = await answer.events.get()
                except TimeoutError:
                    yield ": still working\n\n"
                    continue
                if isinstance(event, Ended):
                    await attach_runs(self._runs, [event.reply])
                yield f"data: {event.model_dump_json()}\n\n"
                if isinstance(event, Ended):
                    return
        finally:
            answer.token.cancel()
