from pydantic import BaseModel, ConfigDict, JsonValue


class RunRequest(BaseModel):
    """The request as it left Jimi, without the messages, the system prompt and the headers."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    path: str
    fields: dict[str, JsonValue]
    can_rebuild: bool
    """Whether these fields and the messages together make exactly the body that was sent."""


class RequestField(BaseModel):
    name: str
    """In the provider's own words. A dot leads into a nested field."""
    meaning: str | None
    """The same word for every provider, for example ``max_tokens``. ``None`` if not known."""
    value: JsonValue = None


class RequestDetails(BaseModel):
    path: str
    fields: list[RequestField]
    not_sent: list[RequestField]
    """Common fields that the request did not have."""
    body: dict[str, JsonValue] | None
    """The whole body, with the messages. ``None`` if it cannot be rebuilt exactly."""
