import pytest
from database_guard import require_test_database
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class _TestEnvironment(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    test_database_url: str = ""


@pytest.fixture(scope="session")
def database_url() -> URL:
    raw_url = _TestEnvironment().test_database_url
    if not raw_url:
        pytest.fail("Set TEST_DATABASE_URL in .env. DATABASE_URL is never used by tests.")
    return require_test_database(raw_url)
