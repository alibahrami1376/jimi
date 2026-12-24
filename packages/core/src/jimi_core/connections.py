"""The kinds of model Jimi can connect to, and how each one is built."""

from enum import StrEnum
from typing import NamedTuple, Self
from urllib.parse import urlsplit

from langchain_core.language_models import BaseChatModel
from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator

from jimi_core.config import Settings
from jimi_core.fake_model import TestModel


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


def build_model(connection: Connection, key: SecretStr | None) -> BaseChatModel:
    """Build the LangChain model. Makes no request.

    There are no automatic retries: each run is one request, and the user decides on the next.
    Each library is imported only when it is needed, because the three together take many
    seconds to load. Call this in a thread.
    """
    match connection.type:
        case ConnectionType.OPENAI | ConnectionType.OPENAI_COMPATIBLE:
            from langchain_openai import ChatOpenAI

            return ChatOpenAI(
                model=connection.model,
                base_url=connection.address or ADDRESSES[ConnectionType.OPENAI],
                # Never None, which would make the library look for OPENAI_API_KEY itself.
                api_key=key or SecretStr("none"),
                max_retries=0,
                stream_usage=True,
            )
        case ConnectionType.ANTHROPIC:
            from langchain_anthropic import ChatAnthropic

            return ChatAnthropic(
                model_name=connection.model,
                timeout=None,
                stop=None,
                base_url=ADDRESSES[connection.type],
                api_key=key or SecretStr("none"),
                max_retries=0,
            )
        case ConnectionType.GOOGLE:
            from langchain_google_genai import ChatGoogleGenerativeAI

            return ChatGoogleGenerativeAI(
                model=connection.model,
                base_url=ADDRESSES[connection.type],
                api_key=key or SecretStr("none"),
                max_retries=0,
                vertexai=False,
            )
        case ConnectionType.TEST:
            return TestModel(scenario=connection.model)
