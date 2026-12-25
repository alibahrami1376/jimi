"""The chat's own tables, and everything that reads or writes them."""

from collections.abc import Sequence
from enum import StrEnum
from typing import Literal, NamedTuple
from uuid import UUID, uuid4

from jimi_sdk import ModelErrorCode, ModuleDatabase, OptionName, Run
from pydantic import AwareDatetime, BaseModel
from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    MetaData,
    Table,
    Text,
    Uuid,
    delete,
    func,
    insert,
    select,
    update,
)
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import ARRAY, JSONB

from jimi_module_chat.settings import ChatSettings

TITLE_LENGTH = 60

metadata = MetaData()

conversations = Table(
    "conversations",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("title", Text, nullable=False),
    Column("settings", JSONB, nullable=False),
    Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
)

messages = Table(
    "messages",
    metadata,
    Column("id", BigInteger, primary_key=True),
    Column("conversation_id", Uuid, ForeignKey("conversations.id"), nullable=False),
    Column("role", Text, nullable=False),
    Column("text", Text, nullable=False),
    Column("state", Text, nullable=False),
    Column("error", Text),
    Column("cut_short", Boolean, nullable=False),
    Column("run_id", Uuid),
    Column("sent_ids", ARRAY(BigInteger)),
    Column("system_prompt", Text),
    Column("history_limit", Integer),
    Column("refused_options", ARRAY(Text)),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
)


settings = Table(
    "settings",
    metadata,
    Column("key", Text, primary_key=True),
    Column("value", JSONB, nullable=False),
)

# The key of the settings that a new conversation starts with.
NEW_CONVERSATION = "new_conversation"


class MessageState(StrEnum):
    COMPLETE = "complete"
    ANSWERING = "answering"
    STOPPED = "stopped"
    FAILED = "failed"
    INTERRUPTED = "interrupted"
    """Jimi stopped in the middle of the reply. Worked out when read, never stored."""


class Message(BaseModel):
    id: int
    role: Literal["user", "assistant"]
    text: str
    state: MessageState
    error: ModelErrorCode | None
    refused_options: tuple[OptionName, ...] | None = None
    """The settings that caused the error, if it was about them."""
    cut_short: bool
    """The model reached its longest answer and stopped there."""
    run_id: UUID | None
    created_at: AwareDatetime
    run: Run | None = None
    """Not stored here, but read from the core. ``None`` until the reply ends, or without a call."""


class SentRecord(NamedTuple):
    ids: Sequence[int] | None
    """The messages that went out for a reply. ``None`` if that was not recorded."""
    system_prompt: str | None
    history_limit: int | None


class Conversation(BaseModel):
    id: UUID
    title: str
    """Empty until the first message or a rename."""
    updated_at: AwareDatetime


MESSAGE_COLUMNS = [messages.c[name] for name in Message.model_fields if name != "run"]
CONVERSATION_COLUMNS = [conversations.c[name] for name in Conversation.model_fields]


class Store:
    def __init__(self, database: ModuleDatabase) -> None:
        self._database = database

    async def list_conversations(self) -> list[Conversation]:
        query = select(*CONVERSATION_COLUMNS).order_by(
            conversations.c.updated_at.desc(), conversations.c.id
        )
        async with self._database.transaction() as connection:
            rows = (await connection.execute(query)).mappings().all()
        return [Conversation.model_validate(dict(row)) for row in rows]

    async def create_conversation(self) -> Conversation:
        """Start one with a copy of the default settings."""
        query = select(settings.c.value).where(settings.c.key == NEW_CONVERSATION)
        async with self._database.transaction() as connection:
            value = await connection.scalar(query)
            statement = (
                insert(conversations)
                .values(id=uuid4(), title="", settings=value or {})
                .returning(*CONVERSATION_COLUMNS)
            )
            row = (await connection.execute(statement)).mappings().one()
        return Conversation.model_validate(dict(row))

    async def get_conversation(self, id: UUID) -> Conversation | None:
        query = select(*CONVERSATION_COLUMNS).where(conversations.c.id == id)
        async with self._database.transaction() as connection:
            row = (await connection.execute(query)).mappings().first()
        return Conversation.model_validate(dict(row)) if row else None

    async def rename_conversation(self, id: UUID, title: str) -> Conversation | None:
        statement = (
            update(conversations)
            .where(conversations.c.id == id)
            .values(title=title)
            .returning(*CONVERSATION_COLUMNS)
        )
        async with self._database.transaction() as connection:
            row = (await connection.execute(statement)).mappings().first()
        return Conversation.model_validate(dict(row)) if row else None

    async def delete_conversation(self, id: UUID) -> bool:
        statement = delete(conversations).where(conversations.c.id == id)
        async with self._database.transaction() as connection:
            return (await connection.execute(statement)).rowcount > 0

    async def list_messages(self, conversation_id: UUID) -> list[Message]:
        query = (
            select(*MESSAGE_COLUMNS)
            .where(messages.c.conversation_id == conversation_id)
            .order_by(messages.c.id)
        )
        async with self._database.transaction() as connection:
            rows = (await connection.execute(query)).mappings().all()
        return [Message.model_validate(dict(row)) for row in rows]

    async def add_exchange(
        self, conversation_id: UUID, text: str, run_id: UUID
    ) -> tuple[Message, Message] | None:
        """Save the user's message and an empty reply. ``None`` if there is no conversation."""
        title = " ".join(text.split())
        if len(title) > TITLE_LENGTH:
            title = title[: TITLE_LENGTH - 1] + "…"
        async with self._database.transaction() as connection:
            touched = await connection.execute(
                update(conversations)
                .where(conversations.c.id == conversation_id)
                .values(
                    updated_at=func.now(),
                    title=func.coalesce(func.nullif(conversations.c.title, ""), title),
                )
            )
            if touched.rowcount == 0:
                return None
            saved: list[Message] = []
            for values in (
                {"role": "user", "text": text, "state": MessageState.COMPLETE},
                {
                    "role": "assistant",
                    "text": "",
                    "state": MessageState.ANSWERING,
                    "run_id": run_id,
                },
            ):
                row = await connection.execute(
                    insert(messages)
                    .values(conversation_id=conversation_id, cut_short=False, **values)
                    .returning(*MESSAGE_COLUMNS)
                )
                saved.append(Message.model_validate(dict(row.mappings().one())))
        return saved[0], saved[1]

    async def save_reply(self, reply: Message) -> None:
        async with self._database.transaction() as connection:
            await connection.execute(
                update(messages)
                .where(messages.c.id == reply.id)
                .values(
                    text=reply.text,
                    state=reply.state,
                    error=reply.error,
                    refused_options=reply.refused_options,
                    cut_short=reply.cut_short,
                )
            )

    async def save_sent(self, reply_id: int, sent: SentRecord) -> None:
        async with self._database.transaction() as connection:
            await connection.execute(
                update(messages)
                .where(messages.c.id == reply_id)
                .values(
                    sent_ids=sent.ids,
                    system_prompt=sent.system_prompt,
                    history_limit=sent.history_limit,
                )
            )

    async def get_sent(self, reply_id: int) -> SentRecord:
        query = select(messages.c.sent_ids, messages.c.system_prompt, messages.c.history_limit)
        async with self._database.transaction() as connection:
            row = (await connection.execute(query.where(messages.c.id == reply_id))).one()
        return SentRecord(*row)

    async def get_settings(self, conversation_id: UUID) -> ChatSettings | None:
        query = select(conversations.c.settings).where(conversations.c.id == conversation_id)
        async with self._database.transaction() as connection:
            row = (await connection.execute(query)).first()
        return ChatSettings.model_validate(row[0]) if row else None

    async def save_settings(self, conversation_id: UUID, new: ChatSettings) -> bool:
        statement = (
            update(conversations)
            .where(conversations.c.id == conversation_id)
            .values(settings=new.model_dump(mode="json"))
        )
        async with self._database.transaction() as connection:
            return (await connection.execute(statement)).rowcount > 0

    async def get_default_settings(self) -> ChatSettings:
        query = select(settings.c.value).where(settings.c.key == NEW_CONVERSATION)
        async with self._database.transaction() as connection:
            value = await connection.scalar(query)
        return ChatSettings.model_validate(value or {})

    async def save_default_settings(self, new: ChatSettings) -> None:
        value = new.model_dump(mode="json")
        statement = postgresql.insert(settings).values(key=NEW_CONVERSATION, value=value)
        async with self._database.transaction() as connection:
            await connection.execute(
                statement.on_conflict_do_update(index_elements=["key"], set_={"value": value})
            )
