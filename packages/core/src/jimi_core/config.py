from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError


class Settings(BaseSettings):
    """Read from the environment, then from ``.env`` in the current folder."""

    # Hiding input keeps a mistyped DATABASE_URL, password included, out of errors.
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", frozen=True, hide_input_in_errors=True
    )

    database_url: SecretStr

    @field_validator("database_url")
    @classmethod
    def _check_database_url(cls, value: SecretStr) -> SecretStr:
        try:
            url = make_url(value.get_secret_value())
        except ArgumentError, ValueError:
            raise ValueError("must be a database URL") from None
        if url.drivername != "postgresql+asyncpg":
            raise ValueError("must start with postgresql+asyncpg://")
        if not url.database:
            raise ValueError("must name a database")
        return value

    @property
    def sqlalchemy_url(self) -> URL:
        return make_url(self.database_url.get_secret_value())


def load_settings() -> Settings:
    return Settings()  # pyright: ignore[reportCallIssue]  # values come from the environment
