"""What the user can set for a conversation. Everything that is empty is not sent."""

from typing import Annotated, Self

from jimi_sdk import GenerationOptions
from pydantic import BaseModel, ConfigDict, Field, model_validator


class ChatSettings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    system_prompt: Annotated[str, Field(max_length=100_000)] | None = None
    options: GenerationOptions = GenerationOptions()
    history_limit: Annotated[int, Field(ge=1, le=1_000_000)] | None = None
    """How many messages go out, with the new one. ``None`` sends all of them."""

    @model_validator(mode="after")
    def _check_text(self) -> Self:
        if self.system_prompt is not None and not self.system_prompt.strip():
            raise ValueError("an empty system prompt must be null")
        if "\x00" in "".join((self.system_prompt or "", *self.options.stop)):
            raise ValueError("may not contain NUL characters")
        return self
