from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from jimi_sdk import ModelGateway, ModelState, RunReader
from pydantic import AfterValidator, BaseModel, StringConstraints

from jimi_module_chat.answers import AlreadyAnsweringError, Answers
from jimi_module_chat.history import NextRequest, SentView, preview, view
from jimi_module_chat.runs import attach_runs
from jimi_module_chat.settings import ChatSettings
from jimi_module_chat.store import Conversation, Message, MessageState, Store


def _without_nul(value: str) -> str:
    if "\x00" in value:
        raise ValueError("may not contain NUL characters")
    return value


Title = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    AfterValidator(_without_nul),
]
Text = Annotated[
    str,
    StringConstraints(max_length=100_000, pattern=r"\S"),
    AfterValidator(_without_nul),
]


class Rename(BaseModel):
    title: Title


class NewMessage(BaseModel):
    text: Text


class ConversationWithMessages(Conversation):
    messages: list[Message]
    settings: ChatSettings


class PreviewRequest(BaseModel):
    conversation: UUID | None
    """``None`` for a conversation that has not started."""
    settings: ChatSettings


def _not_found() -> HTTPException:
    return HTTPException(404, "There is no such conversation.")


def create_router(
    store: Store, answers: Answers, models: ModelGateway, runs: RunReader
) -> APIRouter:
    router = APIRouter()

    @router.get("/model")
    async def get_model() -> ModelState:  # pyright: ignore[reportUnusedFunction]
        return await models.state()

    @router.get("/conversations")
    async def list_conversations() -> list[Conversation]:  # pyright: ignore[reportUnusedFunction]
        return await store.list_conversations()

    @router.post("/conversations", status_code=201)
    async def create_conversation() -> ConversationWithMessages:  # pyright: ignore[reportUnusedFunction]
        conversation = await store.create_conversation()
        settings = await store.get_settings(conversation.id) or ChatSettings()
        return ConversationWithMessages(**conversation.model_dump(), messages=[], settings=settings)

    @router.get("/conversations/{id}")
    async def get_conversation(id: UUID) -> ConversationWithMessages:  # pyright: ignore[reportUnusedFunction]
        # Asked first: a reply that ends in between is then read in its final state.
        active = answers.is_active(id)
        conversation = await store.get_conversation(id)
        if conversation is None:
            raise _not_found()
        messages = await store.list_messages(id)
        for message in messages:
            if message.state is MessageState.ANSWERING and not active:
                message.state = MessageState.INTERRUPTED
        await attach_runs(runs, messages)
        settings = await store.get_settings(id) or ChatSettings()
        return ConversationWithMessages(
            **conversation.model_dump(), messages=messages, settings=settings
        )

    @router.get("/conversations/{id}/replies/{reply_id}/sent")
    async def get_sent(id: UUID, reply_id: int) -> SentView:  # pyright: ignore[reportUnusedFunction]
        messages = await store.list_messages(id)
        reply = next((m for m in messages if m.id == reply_id and m.role == "assistant"), None)
        if reply is None:
            raise HTTPException(404, "There is no such reply.")
        earlier = [message for message in messages if message.id < reply_id]
        return await view(runs, reply, earlier, await store.get_sent(reply_id))

    @router.put("/conversations/{id}/settings")
    async def put_settings(id: UUID, new: ChatSettings) -> ChatSettings:  # pyright: ignore[reportUnusedFunction]
        if not await store.save_settings(id, new):
            raise _not_found()
        return new

    @router.get("/default-settings")
    async def get_default_settings() -> ChatSettings:  # pyright: ignore[reportUnusedFunction]
        return await store.get_default_settings()

    @router.put("/default-settings")
    async def put_default_settings(new: ChatSettings) -> ChatSettings:  # pyright: ignore[reportUnusedFunction]
        await store.save_default_settings(new)
        return new

    @router.post("/preview")
    async def preview_next(new: PreviewRequest) -> NextRequest:  # pyright: ignore[reportUnusedFunction]
        """Say what the next message would send. Sends nothing."""
        earlier = await store.list_messages(new.conversation) if new.conversation else []
        return await preview(models, earlier, new.settings)

    @router.patch("/conversations/{id}")
    async def rename_conversation(id: UUID, change: Rename) -> Conversation:  # pyright: ignore[reportUnusedFunction]
        conversation = await store.rename_conversation(id, change.title)
        if conversation is None:
            raise _not_found()
        return conversation

    @router.delete("/conversations/{id}", status_code=204)
    async def delete_conversation(id: UUID) -> None:  # pyright: ignore[reportUnusedFunction]
        await answers.stop(id)
        if not await store.delete_conversation(id):
            raise _not_found()

    @router.post("/conversations/{id}/messages")
    async def send_message(id: UUID, new: NewMessage) -> StreamingResponse:  # pyright: ignore[reportUnusedFunction]
        """Answer with server-sent events: ``start``, any number of ``delta``, then ``end``."""
        try:
            events = await answers.start(id, new.text)
        except AlreadyAnsweringError:
            raise HTTPException(409, "This conversation is still being answered.") from None
        if events is None:
            raise _not_found()
        headers = {"Cache-Control": "no-store"}
        return StreamingResponse(events, media_type="text/event-stream", headers=headers)

    @router.post("/conversations/{id}/stop", status_code=204)
    async def stop(id: UUID) -> None:  # pyright: ignore[reportUnusedFunction]
        await answers.stop(id)

    return router
