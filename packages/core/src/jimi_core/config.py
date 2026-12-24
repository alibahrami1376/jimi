from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError


class Settings(BaseSettings):
    """Read from the environment, then from ``.env`` in the current folder."""

    # Hiding input keeps a mistyped DATABASE_URL, password included, out of errors.
    model_config = SettingsConfigDict(
        env_file=".env",
        env_ignore_empty=True,
        extra="ignore",
        frozen=True,
        hide_input_in_errors=True,
    )

    database_url: SecretStr

    # Model keys live only here: never in the database, the logs or an API response.
    openai_api_key: SecretStr | None = None
    openai_compatible_api_key: SecretStr | None = None
    anthropic_api_key: SecretStr | None = None
    google_api_key: SecretStr | None = None

    # Each one that is set wins over the choice saved in Settings. They are checked when they are
    # used, in model_choice.py, so that a mistake is shown in Settings and does not stop Jimi.
    jimi_model_provider: str | None = None
    jimi_model_name: str | None = None
    jimi_model_base_url: str | None = None

    jimi_test_model: bool = False
    """Offers the built-in test model in Settings."""
    jimi_langsmith_tracing: bool = False
    """Lets LangChain send whole conversations to LangSmith."""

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

    @property
    def secrets(self) -> list[str]:
        """Everything that must never appear in a log."""
        keys = (
            self.openai_api_key,
            self.openai_compatible_api_key,
            self.anthropic_api_key,
            self.google_api_key,
        )
        values = [key.get_secret_value() for key in keys if key]
        return [*values, self.sqlalchemy_url.password or ""]


def load_settings() -> Settings:
    return Settings()  # pyright: ignore[reportCallIssue]  # values come from the environment
