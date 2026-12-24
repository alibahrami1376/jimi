from typing import Any

import pytest
from jimi_sdk import SDK_VERSION, ModuleManifest
from pydantic import ValidationError

VALID: dict[str, Any] = {
    "id": "chat",
    "name": "Chat",
    "version": "1.2.0",
    "sdk_version": ">=0.1,<0.2",
    "permissions": ["runs:read"],
}


def test_valid_manifest() -> None:
    manifest = ModuleManifest.model_validate(VALID)
    assert manifest.permissions == {"runs:read"}
    assert manifest.supports_sdk(SDK_VERSION)
    assert not manifest.supports_sdk("0.2.0")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("id", "Chat"),
        ("id", "1chat"),
        ("id", "chat-x"),
        ("id", "chat\n"),
        ("id", "core"),
        ("id", "public"),
        ("id", "information_schema"),
        ("id", "pg_notes"),
        ("name", "   "),
        ("version", "latest"),
        ("sdk_version", "0.1"),
        ("sdk_version", ""),
        ("permissions", ["everything"]),
        ("unknown", 1),
    ],
)
def test_invalid_manifest(field: str, value: object) -> None:
    with pytest.raises(ValidationError) as caught:
        ModuleManifest.model_validate({**VALID, field: value})
    assert caught.value.errors()[0]["loc"][0] == field
