import json
import threading
import time
from collections.abc import AsyncIterator, Iterator
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from jimi_sdk import ModelErrorCode, ModelEvent, ModelFailed

# The fixtures come from modules/conftest.py. They run the real app on jimi_test: `client` in
# this process, `live` behind a real HTTP server, which is needed to see a reply arrive in parts.
URL = "/api/modules/chat"
type Client = TestClient | httpx2.Client


def use_model(client: Client, scenario: str) -> None:
    connection = {"type": "test", "model": scenario}
    assert client.put("/api/model", json=connection).status_code == 200


def create(client: Client) -> str:
    return client.post(f"{URL}/conversations").json()["id"]


def read(client: Client, id: str) -> dict[str, Any]:
    return client.get(f"{URL}/conversations/{id}").json()


def events(lines: Iterator[str]) -> Iterator[dict[str, Any]]:
    for line in lines:
        if line.startswith("data: "):
            yield json.loads(line.removeprefix("data: "))


def send(client: Client, id: str, text: str) -> list[dict[str, Any]]:
    url = f"{URL}/conversations/{id}/messages"
    with client.stream("POST", url, json={"text": text}) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        return list(events(response.iter_lines()))


def wait_for_state(client: Client, id: str, state: str) -> dict[str, Any]:
    deadline = time.monotonic() + 10
    while (reply := read(client, id)["messages"][-1])["state"] != state:
        assert time.monotonic() < deadline, reply["state"]
        time.sleep(0.05)
    return reply


def test_conversation_is_answered_and_kept(client: TestClient) -> None:
    use_model(client, "normal")
    id = create(client)
    assert read(client, id)["title"] == ""

    got = send(client, id, "  سلام   دنیا\n<b>hi</b>")
    assert [event["type"] for event in got[:2]] == ["start", "delta"]
    assert [event["type"] for event in got].count("end") == 1
    text = "".join(event["text"] for event in got if event["type"] == "delta")
    assert got[-1]["reply"]["text"] == text
    assert text.endswith("<b>hi</b>")

    conversation = read(client, id)
    assert conversation["title"] == "سلام دنیا <b>hi</b>"
    user, reply = conversation["messages"]
    assert (user["role"], user["text"]) == ("user", "  سلام   دنیا\n<b>hi</b>")
    assert (reply["role"], reply["state"], reply["text"]) == ("assistant", "complete", text)
    assert reply["run_id"]
    # The test model reports no tokens, and none are made up.
    assert reply["run"] == got[-1]["reply"]["run"]
    assert reply["run"]["duration_ms"] >= 0
    assert reply["run"]["input_tokens"] is reply["run"]["output_tokens"] is None
    assert (reply["run"]["model"], reply["run"]["status"]) == ("normal", "completed")
    assert got[0]["reply"]["run"] is user["run"] is None
    assert client.get(f"{URL}/conversations").json()[0]["id"] == id


def test_rename_and_delete(client: TestClient) -> None:
    id = create(client)
    url = f"{URL}/conversations/{id}"
    assert client.patch(url, json={"title": " My chat "}).json()["title"] == "My chat"
    assert client.patch(url, json={"title": "  "}).status_code == 422
    send(client, id, "hello")
    assert read(client, id)["title"] == "My chat"
    assert client.delete(url).status_code == 204
    for response in (client.get(url), client.delete(url), client.patch(url, json={"title": "x"})):
        assert response.status_code == 404
    assert client.post(f"{url}/messages", json={"text": "x"}).status_code == 404
    assert client.post(f"{url}/messages", json={"text": "x"}).status_code == 404


@pytest.mark.parametrize("text", ["", " \n ", "a\x00b", "x" * 100_001])
def test_unusable_text_is_refused(client: TestClient, text: str) -> None:
    id = create(client)
    response = client.post(f"{URL}/conversations/{id}/messages", json={"text": text})
    assert response.status_code == 422
    assert read(client, id)["messages"] == []


def test_failed_reply_keeps_its_text(client: TestClient) -> None:
    use_model(client, "error")
    id = create(client)
    end = send(client, id, "hello")[-1]
    assert (end["reply"]["state"], end["reply"]["error"]) == ("failed", "network")
    assert end["reply"]["text"]
    run = end["reply"]["run"]
    assert (run["status"], run["error"]) == ("failed", "network")
    assert run["duration_ms"] >= 0
    assert read(client, id)["messages"][-1] == end["reply"]

    use_model(client, "normal")
    assert send(client, id, "again")[-1]["reply"]["state"] == "complete"
    assert len(read(client, id)["messages"]) == 4


def test_missing_key_is_reported(client: TestClient) -> None:
    client.put("/api/model", json={"type": "openai", "model": "any"})
    state = client.get(f"{URL}/model").json()
    assert (state["model"], state["is_test"]) == ("any", False)
    assert state["problem"] == "missing_key"
    id = create(client)
    assert send(client, id, "hello")[-1]["reply"]["error"] == "missing_key"
    assert read(client, id)["messages"][-1]["run"] is None  # no call was made


def test_stop_and_second_send(live: httpx2.Client, client: TestClient) -> None:
    use_model(live, "slow")
    id = create(live)
    url = f"{URL}/conversations/{id}"
    with live.stream("POST", f"{url}/messages", json={"text": "hello"}) as response:
        incoming = events(response.iter_lines())
        start = next(incoming)
        assert (start["type"], start["reply"]["state"]) == ("start", "answering")
        assert next(incoming)["type"] == "delta"
        assert read(live, id)["messages"][-1]["state"] == "answering"
        assert live.post(f"{url}/messages", json={"text": "too soon"}).status_code == 409

        # A server that is not writing this reply knows that nobody will finish it.
        assert read(client, id)["messages"][-1]["state"] == "interrupted"

        assert live.post(f"{url}/stop").status_code == 204
        end = list(incoming)[-1]
    assert end["reply"]["state"] == "stopped"
    assert end["reply"]["text"]
    messages = read(live, id)["messages"]
    assert messages[-1] == end["reply"]
    assert len(messages) == 2
    assert live.post(f"{url}/stop").status_code == 204  # nothing left to stop


def test_closing_the_page_stops_the_reply(live: httpx2.Client) -> None:
    use_model(live, "slow")
    id = create(live)
    url = f"{URL}/conversations/{id}/messages"
    with live.stream("POST", url, json={"text": "hello"}) as response:
        incoming = events(response.iter_lines())
        next(incoming)
        next(incoming)
    assert wait_for_state(live, id, "stopped")["text"]


def test_delete_while_answering(live: httpx2.Client) -> None:
    use_model(live, "slow")
    id = create(live)
    got: list[dict[str, Any]] = []
    thread = threading.Thread(target=lambda: got.extend(send(live, id, "hello")))
    thread.start()
    deadline = time.monotonic() + 10
    while not read(live, id)["messages"]:
        assert time.monotonic() < deadline
    assert live.delete(f"{URL}/conversations/{id}").status_code == 204
    thread.join(10)
    assert got[-1]["reply"]["state"] == "stopped"
    assert live.get(f"{URL}/conversations/{id}").status_code == 404


def test_switched_off_chat_does_not_answer(client: TestClient) -> None:
    id = create(client)
    assert client.patch(URL, json={"enabled": False}).json()["state"] == "disabled"
    assert client.get(f"{URL}/conversations").status_code == 404
    response = client.post(f"{URL}/conversations/{id}/messages", json={"text": "x"})
    assert response.status_code == 404
    assert client.get("/api/health").json()["status"] == "ok"
    assert client.patch(URL, json={"enabled": True}).json()["state"] == "enabled"
    assert read(client, id)["messages"] == []


def sent(client: Client, id: str, reply: int) -> dict[str, Any]:
    return client.get(f"{URL}/conversations/{id}/replies/{reply}/sent").json()


def test_each_reply_keeps_what_was_sent_for_it(client: TestClient) -> None:
    id = create(client)
    client.put("/api/model", json={"type": "openai", "model": "any"})
    send(client, id, "one")  # the key is missing, so this reply has no text
    use_model(client, "error")
    send(client, id, "two")
    use_model(client, "normal")
    send(client, id, "three")

    one, empty, two, partial, three, last = [m["id"] for m in read(client, id)["messages"]]
    got = sent(client, id, last)
    assert got["sent"] == [one, two, partial, three]
    assert got["left_out"] == [{"id": empty, "reason": "no_text"}]
    assert got["recorded"]
    assert got["request"] is None  # the test model gets no request
    assert sent(client, id, partial)["sent"] == [one, two]

    url = f"{URL}/conversations/{id}/replies"
    assert client.get(f"{url}/{one}/sent").status_code == 404
    assert (
        client.get(f"{URL}/conversations/{create(client)}/replies/{last}/sent").status_code == 404
    )


SETTINGS: dict[str, Any] = {
    "system_prompt": "کوتاه جواب بده.",
    "options": {"temperature": 0.2, "top_p": None, "max_tokens": 50, "stop": ["END"]},
    "history_limit": 2,
}
EMPTY: dict[str, Any] = {
    "system_prompt": None,
    "options": {"temperature": None, "top_p": None, "max_tokens": None, "stop": []},
    "history_limit": None,
}


def test_settings_belong_to_one_conversation(client: TestClient, live: httpx2.Client) -> None:
    one, other = create(client), create(client)
    url = f"{URL}/conversations/{one}/settings"
    assert read(client, one)["settings"] == EMPTY
    assert client.put(url, json=SETTINGS).json() == SETTINGS
    assert read(live, one)["settings"] == SETTINGS  # another process, as after a restart
    assert read(client, other)["settings"] == EMPTY
    assert read(client, create(client))["settings"] == EMPTY

    default = f"{URL}/default-settings"
    assert client.get(default).json() == EMPTY
    client.put(default, json=SETTINGS)
    try:
        started = create(live)
        assert read(client, started)["settings"] == SETTINGS
        assert read(client, other)["settings"] == EMPTY
        client.put(default, json=EMPTY)
        assert read(client, started)["settings"] == SETTINGS  # it has a copy of its own
    finally:
        client.put(default, json=EMPTY)
    missing = f"{URL}/conversations/00000000-0000-0000-0000-000000000000/settings"
    assert client.put(missing, json=EMPTY).status_code == 404


@pytest.mark.parametrize(
    "change",
    [
        {"system_prompt": "  "},
        {"system_prompt": "a\x00b"},
        {"history_limit": 0},
        {"options": {"stop": ["\x00"]}},
        {"options": {"top_p": 2}},
        {"api_key": "x"},
    ],
)
def test_impossible_settings_are_refused(client: TestClient, change: dict[str, Any]) -> None:
    url = f"{URL}/conversations/{create(client)}/settings"
    assert client.put(url, json=change).status_code == 422


def test_history_limit(client: TestClient) -> None:
    use_model(client, "normal")
    id = create(client)
    url = f"{URL}/conversations/{id}/settings"
    for text in ("one", "two"):
        send(client, id, text)
    ids = [message["id"] for message in read(client, id)["messages"]]

    def next_request(limit: int | None) -> dict[str, Any]:
        settings = EMPTY | {"history_limit": limit}
        client.put(url, json=settings)
        body = {"conversation": id, "settings": settings}
        return client.post(f"{URL}/preview", json=body).json()

    assert next_request(None)["sent"] == ids
    assert next_request(100)["sent"] == ids
    assert next_request(3)["sent"] == ids[2:]
    only_new = next_request(1)
    assert only_new["sent"] == []
    assert {left["reason"] for left in only_new["left_out"]} == {"limit"}

    # The limit alone would start with a reply.
    preview = next_request(2)
    assert preview["sent"] == []
    reasons = ["limit", "limit", "limit", "starts_with_reply"]
    assert [left["reason"] for left in preview["left_out"]] == reasons
    got = sent(client, id, send(client, id, "three")[-1]["reply"]["id"])
    assert got["sent"] == [read(client, id)["messages"][4]["id"]]
    assert got["left_out"] == preview["left_out"]


def test_settings_reach_the_next_request(client: TestClient) -> None:
    client.put("/api/model", json={"type": "google", "model": "any"})
    id = create(client)
    body = {"conversation": id, "settings": SETTINGS}
    preview = client.post(f"{URL}/preview", json=body).json()
    values = {field["meaning"]: field["value"] for field in preview["request"]["fields"]}
    assert (values["temperature"], values["max_tokens"], values["stop"]) == (0.2, 50, ["END"])
    assert [field["meaning"] for field in preview["request"]["not_sent"]] == ["top_p", "tools"]
    assert preview["request"]["body"] is preview["problem"] is None

    too_hot = {"options": {"temperature": 3}}
    preview = client.post(f"{URL}/preview", json={"conversation": None, "settings": too_hot}).json()
    assert (preview["problem"], preview["request"]) == ("option_not_accepted", None)
    assert preview["refused_options"] == ["temperature"]

    use_model(client, "normal")
    client.put(f"{URL}/conversations/{id}/settings", json=SETTINGS)
    reply = send(client, id, "hello")[-1]["reply"]
    client.put(f"{URL}/conversations/{id}/settings", json=EMPTY)
    # Later changes do not touch what was sent before.
    assert sent(client, id, reply["id"])["system_prompt"] == SETTINGS["system_prompt"]


def test_refused_setting_is_named(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    async def refuse(*args: object, **kwargs: object) -> AsyncIterator[ModelEvent]:
        code = ModelErrorCode.OPTION_NOT_ACCEPTED
        yield ModelFailed(code=code, message="no", options=("top_p",))

    id = create(client)
    monkeypatch.setattr("jimi_core.gateway.ModuleModels.stream", refuse)
    reply = send(client, id, "hello")[-1]["reply"]
    assert (reply["error"], reply["refused_options"]) == ("option_not_accepted", ["top_p"])
    assert read(client, id)["messages"][-1]["refused_options"] == ["top_p"]
