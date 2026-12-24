from importlib.metadata import version as installed_version
from typing import Annotated, Literal

from packaging.specifiers import InvalidSpecifier, SpecifierSet
from packaging.version import InvalidVersion, Version
from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints, field_validator

SDK_VERSION = installed_version("jimi-sdk")

# A module's id is also the name of its database schema.
RESERVED_IDS = frozenset({"core", "public", "information_schema"})


def _check_not_reserved(value: str) -> str:
    if value in RESERVED_IDS or value.startswith("pg_"):
        raise ValueError("is reserved by Jimi or PostgreSQL")
    return value


ModuleId = Annotated[
    str,
    StringConstraints(pattern=r"^[a-z][a-z0-9_]{1,39}$"),
    AfterValidator(_check_not_reserved),
]
ModuleName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Permission = Literal[
    "models:use",  # ModuleContext.models: send text to the connected model, which may cost money
    "runs:read",  # ModuleContext.runs: read the records of the module's own model calls
    "settings:use",  # ModuleContext.settings: keep the module's own settings
]


class ModuleManifest(BaseModel):
    """Who a module is, which SDK it works with, and what it asks to do."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: ModuleId
    name: ModuleName
    version: str
    sdk_version: str
    """Range of supported SDK versions, for example ``>=0.1,<0.2``."""
    permissions: frozenset[Permission] = frozenset()
    """What the module needs. ModuleContext refuses anything that is not listed here."""

    @field_validator("version")
    @classmethod
    def _check_version(cls, value: str) -> str:
        try:
            return str(Version(value))
        except InvalidVersion as error:
            raise ValueError("must be a valid version, for example 1.2.0") from error

    @field_validator("sdk_version")
    @classmethod
    def _check_sdk_range(cls, value: str) -> str:
        try:
            specifiers = SpecifierSet(value)
        except InvalidSpecifier as error:
            raise ValueError("must be a version range, for example >=0.1,<0.2") from error
        if not specifiers:
            raise ValueError("must not be empty")
        return str(specifiers)

    def supports_sdk(self, version: str = SDK_VERSION) -> bool:
        return SpecifierSet(self.sdk_version).contains(version, prereleases=True)
