from typing import Protocol

from pydantic import JsonValue


class SettingsStore(Protocol):
    """A module's own settings. Not for secrets: values may be shown to the user."""

    async def get(self, key: str) -> JsonValue:
        """Return the stored value, or ``None`` if the key is not set."""
        ...

    async def set(self, key: str, value: JsonValue) -> None: ...

    async def delete(self, key: str) -> None:
        """Remove a key. Removing a key that is not set does nothing."""
        ...
