import pytest
from jimi_core.config import Settings
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL, make_url

KEYS = (
    "openai_api_key",
    "openai_compatible_api_key",
    "anthropic_api_key",
    "google_api_key",
    "jimi_model_provider",
    "jimi_model_name",
    "jimi_model_base_url",
)


class _TestEnvironment(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    test_database_url: str = ""


def require_test_database(raw_url: str) -> URL:
    """Refuse any database that is not clearly a test one, because tests erase data."""
    url = make_url(raw_url)
    if not (url.database or "").endswith("_test"):
        raise RuntimeError(f"Tests need a database named *_test, not {url.database!r}.")
    return url


def read_test_database_url() -> URL:
    raw_url = _TestEnvironment().test_database_url
    if not raw_url:
        pytest.fail("Set TEST_DATABASE_URL in .env. DATABASE_URL is never used by tests.")
    return require_test_database(raw_url)


def make_settings(url: URL, **changes: SecretStr | str | bool | None) -> Settings:
    """Settings for a test. Everything is given, so no real key is ever read from ``.env``."""
    values: dict[str, object] = {key: None for key in KEYS}
    values |= {"jimi_test_model": False, "jimi_langsmith_tracing": False} | changes
    values["database_url"] = SecretStr(url.render_as_string(hide_password=False))
    return Settings.model_validate(values)
