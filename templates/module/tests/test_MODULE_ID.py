from fastapi.testclient import TestClient

# The `client` fixture comes from modules/conftest.py. It runs the real app on jimi_test.
URL = "/api/modules/MODULE_ID"


def test_clicks_are_counted(client: TestClient) -> None:
    before = client.get(f"{URL}/clicks").json()["count"]
    assert client.post(f"{URL}/clicks").json() == {"count": before + 1}
    assert client.get(f"{URL}/clicks").json() == {"count": before + 1}


def test_switched_off_module_does_not_answer(client: TestClient) -> None:
    assert client.patch(URL, json={"enabled": False}).json()["state"] == "disabled"
    assert client.get(f"{URL}/clicks").status_code == 404
    assert client.patch(URL, json={"enabled": True}).json()["state"] == "enabled"
    assert client.get(f"{URL}/clicks").status_code == 200
