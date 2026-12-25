"""The kinds of model Jimi can connect to, and how each one is built."""

import logging
from collections.abc import Awaitable, Callable
from enum import StrEnum
from typing import Any, NamedTuple, Self
from urllib.parse import urlsplit, urlunsplit

import httpx2
from langchain_core.language_models import BaseChatModel
from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator

from jimi_core.config import Settings
from jimi_core.fake_model import TestModel

logger = logging.getLogger(__name__)


class ConnectionType(StrEnum):
    OPENAI = "openai"
    OPENAI_COMPATIBLE = "openai_compatible"
    ANTHROPIC = "anthropic"
    GOOGLE = "google"
    TEST = "test"


class Connection(BaseModel):
    """Which model to call. Stored in the database, so it holds no key."""

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    type: ConnectionType
    model: str = Field(min_length=1, max_length=200)
    address: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def _check_address(self) -> Self:
        if self.type is not ConnectionType.OPENAI_COMPATIBLE:
            if self.address is not None:
                raise ValueError("only an OpenAI-compatible connection has an address")
            return self
        url = urlsplit(self.address or "")
        if url.scheme not in {"http", "https"} or not url.hostname:
            raise ValueError("the address must start with http:// or https://")
        # The address is stored and shown, so nothing secret may hide in it.
        if "@" in url.netloc or url.query or url.fragment:
            raise ValueError("the address may not contain a user name, password or query")
        return self


class KeyInfo(NamedTuple):
    variable: str
    value: SecretStr | None
    required: bool


def key_for(type: ConnectionType, settings: Settings) -> KeyInfo | None:
    """The key of one connection type. No type ever sees the key of another."""
    match type:
        case ConnectionType.OPENAI:
            return KeyInfo("OPENAI_API_KEY", settings.openai_api_key, required=True)
        case ConnectionType.OPENAI_COMPATIBLE:
            # Local servers such as Ollama need no key.
            key = settings.openai_compatible_api_key
            return KeyInfo("OPENAI_COMPATIBLE_API_KEY", key, required=False)
        case ConnectionType.ANTHROPIC:
            return KeyInfo("ANTHROPIC_API_KEY", settings.anthropic_api_key, required=True)
        case ConnectionType.GOOGLE:
            return KeyInfo("GOOGLE_API_KEY", settings.google_api_key, required=True)
        case ConnectionType.TEST:
            return None


# Always passed on explicitly. Left out, the libraries take an address from variables such as
# OPENAI_BASE_URL, and the key would go wherever those point.
ADDRESSES = {
    ConnectionType.OPENAI: "https://api.openai.com/v1",
    ConnectionType.ANTHROPIC: "https://api.anthropic.com",
    ConnectionType.GOOGLE: "https://generativelanguage.googleapis.com",
}


type RequestHook = Callable[[httpx2.Request], Awaitable[None]]


def _add_hook(library_client: Any, hook: RequestHook) -> None:
    """OpenAI's and Anthropic's clients offer no public way to keep their defaults and do this."""
    try:
        hooks = library_client._client.event_hooks["request"]
    except AttributeError:
        # The call matters more than its record.
        logger.error("The library has changed, so requests are not recorded")
        return
    if hook not in hooks:  # the libraries may share one client between models
        hooks.append(hook)


# Nothing listens on the "discard" port.
NOWHERE = "127.0.0.1:9"


def build_model(
    connection: Connection, key: SecretStr | None, on_request: RequestHook, *, offline: bool = False
) -> BaseChatModel:
    """Build the LangChain model. Makes no request. ``on_request`` sees each one before it goes.

    With ``offline`` its address leads nowhere, for a request that must not leave this computer.

    There are no automatic retries: each run is one request, and the user decides on the next.
    Each library is imported only when it is needed, because the three together take many
    seconds to load. Call this in a thread.
    """
    address = connection.address or ADDRESSES.get(connection.type, "")
    if offline:
        address = urlunsplit(("http", NOWHERE, urlsplit(address).path, "", ""))
    match connection.type:
        case ConnectionType.OPENAI | ConnectionType.OPENAI_COMPATIBLE:
            from langchain_openai import ChatOpenAI

            openai = ChatOpenAI(
                model=connection.model,
                base_url=address,
                # Never None, which would make the library look for OPENAI_API_KEY itself.
                api_key=key or SecretStr("none"),
                max_retries=0,
                stream_usage=True,
                # Said explicitly, or the library sets one for some models.
                temperature=None,
            )
            _add_hook(openai.root_async_client, on_request)
            return openai
        case ConnectionType.ANTHROPIC:
            from langchain_anthropic import ChatAnthropic

            anthropic = ChatAnthropic(
                model_name=connection.model,
                timeout=None,
                stop=None,
                base_url=address,
                api_key=key or SecretStr("none"),
                max_retries=0,
            )
            _add_hook(anthropic._async_client, on_request)  # pyright: ignore[reportPrivateUsage]
            return anthropic
        case ConnectionType.GOOGLE:
            from langchain_google_genai import ChatGoogleGenerativeAI

            return ChatGoogleGenerativeAI(
                model=connection.model,
                base_url=address,
                api_key=key or SecretStr("none"),
                max_retries=0,
                vertexai=False,
                temperature=None,  # said explicitly, or the library sets one
                client_args={"event_hooks": {"request": [on_request]}},
            )
        case ConnectionType.TEST:
            return TestModel(scenario=connection.model)
