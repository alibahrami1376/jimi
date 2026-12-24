import pytest
from jimi_core.config import Settings, load_settings
from pydantic import SecretStr, ValidationError


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://jimi:hunter2@127.0.0.1/jimi",
        "postgresql+asyncpg://jimi:hunter2@127.0.0.1",
        "postgresql+asyncpg://jimi:hunter2@127.0.0.1:port/jimi",
        "hunter2",
    ],
)
def test_bad_url_is_refused_without_showing_it(monkeypatch: pytest.MonkeyPatch, url: str) -> None:
    monkeypatch.setenv("DATABASE_URL", url)
    with pytest.raises(ValidationError) as caught:
        load_settings()
    assert "hunter2" not in str(caught.value)


def test_password_is_hidden_in_repr() -> None:
    settings = Settings(database_url=SecretStr("postgresql+asyncpg://jimi:hunter2@127.0.0.1/jimi"))
    assert "hunter2" not in repr(settings)
    assert "hunter2" not in repr(settings.sqlalchemy_url)
    assert settings.sqlalchemy_url.password == "hunter2"


def test_empty_key_lines_mean_no_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://jimi:hunter2@127.0.0.1/jimi")
    for name in ("OPENAI_API_KEY", "JIMI_TEST_MODEL", "JIMI_LANGSMITH_TRACING"):
        monkeypatch.setenv(name, "")
    settings = load_settings()
    assert settings.openai_api_key is None
    assert not settings.jimi_test_model
    assert not settings.jimi_langsmith_tracing
