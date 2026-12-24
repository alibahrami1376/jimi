from collections.abc import Iterable
from importlib.metadata import EntryPoint

import pytest
from database_guard import make_settings
from fake_modules import entry_point
from fastapi.testclient import TestClient
from jimi_core.app import create_app
from jimi_core.gateway import ModelService
from jimi_core.migrate import upgrade
from jimi_core.modules import load_modules
from sqlalchemy import URL, make_url
from sqlalchemy.ext.asyncio import create_async_engine

GOOD = entry_point("good", "good")


def client_for(url: URL, found: Iterable[EntryPoint] = (GOOD,)) -> TestClient:
    return TestClient(create_app(make_settings(url), found), base_url="http://127.0.0.1")


def test_disabled_module_answers_404_at_once_and_after_restart(migrated_url: URL) -> None:
    with client_for(migrated_url) as client:
        assert client.get("/api/modules/good/hello").json() == "hi"

        changed = client.patch("/api/modules/good", json={"enabled": False})
        assert changed.json()["state"] == "disabled"
        assert client.get("/api/modules/good/hello").status_code == 404
        assert client.post("/api/modules/good/hello").status_code == 404
        assert client.get("/api/modules/good/openapi.json").status_code == 404

    with client_for(migrated_url) as client:
        assert client.get("/api/modules").json()[0]["state"] == "disabled"
        assert client.get("/api/modules/good/hello").status_code == 404

        client.patch("/api/modules/good", json={"enabled": True})
        assert client.get("/api/modules/good/hello").status_code == 200


@pytest.mark.parametrize(
    ("id", "attribute", "error"),
    [
        ("missing", "no_such_name", "import_failed"),
        ("thing", "not_a_module", "invalid"),
        ("other", "good", "invalid"),
        ("future", "future_sdk", "incompatible_sdk"),
        ("broken", "fails_to_register", "register_failed"),
        ("wrong", "wrong_schema", "register_failed"),
    ],
)
def test_broken_module_does_not_stop_the_rest(
    migrated_url: URL, id: str, attribute: str, error: str
) -> None:
    with client_for(migrated_url, [entry_point(id, attribute), GOOD]) as client:
        response = client.get("/api/modules")
        states = {module["id"]: module for module in response.json()}
        assert states[id]["state"] == "failed"
        assert states[id]["error"] == error
        assert states["good"]["state"] == "enabled"
        assert "secret detail" not in response.text

        assert client.get("/api/modules/good/hello").status_code == 200
        assert client.get(f"/api/modules/{id}/hello").status_code == 404
        assert client.patch(f"/api/modules/{id}", json={"enabled": True}).status_code == 409


def test_duplicate_ids_all_fail() -> None:
    url = make_url("postgresql+asyncpg://unused/unused")
    engine = create_async_engine(url)
    models = ModelService(engine, make_settings(url))
    modules = load_modules(engine, models, [GOOD, entry_point("good", "future_sdk")])
    assert [(module.id, module.error) for module in modules] == [("good", "duplicate_id")]


def test_unknown_module(migrated_url: URL) -> None:
    with client_for(migrated_url) as client:
        assert client.patch("/api/modules/nope", json={"enabled": True}).status_code == 404


def test_module_uses_its_own_tables(migrated_url: URL) -> None:
    from fake_modules import MIGRATIONS

    upgrade(migrated_url, schema="good", versions=MIGRATIONS / "good")
    with client_for(migrated_url) as client:
        assert client.post("/api/modules/good/items").json() == 1
        assert client.post("/api/modules/good/items").json() == 2


def test_not_migrated_yet(empty_url: URL) -> None:
    with client_for(empty_url) as client:
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/modules").status_code == 503
        assert client.get("/api/modules/good/hello").status_code == 503

        # No restart is needed once the tables exist.
        upgrade(empty_url)
        assert client.get("/api/modules").status_code == 200
