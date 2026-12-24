import logging

import pytest
from database_guard import make_settings
from fake_modules import entry_point
from fastapi.testclient import TestClient
from jimi_core.app import create_app
from pydantic import SecretStr
from sqlalchemy import URL

SECRET = "sk-very-secret"


def client_for(url: URL, **settings: SecretStr | bool | None) -> TestClient:
    app = create_app(make_settings(url, **settings), [entry_point("asks", "asks")])
    return TestClient(app, base_url="http://127.0.0.1")


def test_connection_is_kept_and_the_key_is_never_shown(
    migrated_url: URL, capfd: pytest.CaptureFixture[str]
) -> None:
    with client_for(migrated_url, openai_api_key=SecretStr(SECRET)) as client:
        first = client.get("/api/model")
        assert first.json()["connection"] is None
        options = {option["type"]: option for option in first.json()["options"]}
        assert list(options) == ["openai", "openai_compatible", "anthropic", "google"]
        assert options["openai"] == {
            "type": "openai",
            "key_variable": "OPENAI_API_KEY",
            "key_required": True,
            "key_set": True,
        }
        assert not options["anthropic"]["key_set"]
        assert not options["openai_compatible"]["key_required"]

        saved = client.put("/api/model", json={"type": "openai", "model": " some-model "})
        assert saved.json()["connection"]["model"] == "some-model"
        logging.getLogger("jimi_core").error("a log line with %s", SECRET)

    with client_for(migrated_url) as client:
        again = client.get("/api/model")
        assert again.json()["connection"]["type"] == "openai"
        missing = client.post("/api/model/test", json={"type": "openai", "model": "some-model"})
        assert missing.json() == {"error": "missing_key"}

    assert SECRET not in first.text + saved.text + again.text + missing.text
    logs = capfd.readouterr().err
    assert "a log line with ***" in logs
    assert SECRET not in logs


def test_test_model_needs_its_flag(migrated_url: URL) -> None:
    test = {"type": "test", "model": "normal"}
    with client_for(migrated_url) as client:
        assert client.put("/api/model", json=test).status_code == 409
        assert client.post("/api/model/test", json=test).status_code == 409
    with client_for(migrated_url, jimi_test_model=True) as client:
        assert client.get("/api/model").json()["options"][-1]["type"] == "test"
        assert client.post("/api/model/test", json=test).json() == {"error": None}
        assert client.get("/api/model").json()["connection"] is None  # testing does not save
        lost = client.post("/api/model/test", json={"type": "test", "model": "error"})
        assert lost.json() == {"error": "network"}


def test_bad_values_and_foreign_pages_are_refused(migrated_url: URL) -> None:
    with client_for(migrated_url) as client:
        bad = {"type": "openai", "model": "m", "address": "http://evil.example"}
        assert client.put("/api/model", json=bad).status_code == 422
        foreign = {"origin": "https://evil.example"}
        good = {"type": "openai", "model": "m"}
        assert client.post("/api/model/test", json=good, headers=foreign).status_code == 403


def test_module_gets_only_what_its_manifest_asks_for(migrated_url: URL) -> None:
    with client_for(migrated_url) as client:
        assert client.get("/api/modules/asks/allowed").json() == {
            "models": False,
            "runs": False,
            "settings": True,
        }
        assert client.post("/api/modules/asks/count").json() == 1
        assert client.post("/api/modules/asks/count").json() == 2
        assert client.delete("/api/modules/asks/count").json() is None
