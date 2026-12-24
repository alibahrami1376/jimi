from sqlalchemy import URL
from test_modules import client_for


def test_theme_is_kept_after_restart(migrated_url: URL) -> None:
    with client_for(migrated_url) as client:
        assert client.get("/api/settings").json() == {"theme": "system"}
        assert client.put("/api/settings", json={"theme": "dark"}).status_code == 200
    with client_for(migrated_url) as client:
        assert client.get("/api/settings").json() == {"theme": "dark"}


def test_bad_settings_and_foreign_pages_are_refused(migrated_url: URL) -> None:
    with client_for(migrated_url) as client:
        assert client.put("/api/settings", json={"theme": "pink"}).status_code == 422
        foreign = {"origin": "https://evil.example"}
        assert (
            client.put("/api/settings", json={"theme": "dark"}, headers=foreign).status_code == 403
        )
        assert client.get("/api/settings", headers={"host": "evil.example"}).status_code == 403
        assert client.get("/api/settings").json() == {"theme": "system"}
